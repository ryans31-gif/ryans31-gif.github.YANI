"""Core-owned plugin lifecycle manager."""

import base64
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any
from uuid import UUID

from yani_backend.application.errors import ResourceNotFoundError
from yani_backend.application.plugins.capability_registry import (
    CapabilityRegistration,
    CapabilityRegistry,
)
from yani_backend.application.plugins.compatibility import check_compatibility
from yani_backend.application.plugins.dependency_resolver import resolve_dependencies
from yani_backend.application.plugins.exceptions import (
    PluginConflictError,
    PluginError,
    PluginPackageError,
    PluginPermissionError,
    PluginStateError,
    PluginVerificationError,
)
from yani_backend.application.plugins.manifest import parse_manifest
from yani_backend.application.plugins.package_verifier import (
    extract_package_to_temp,
    validate_package,
)
from yani_backend.application.plugins.permission_broker import review_permissions
from yani_backend.application.plugins.redis_event_bus import (
    PluginEventEnvelope,
    RedisPluginEventBus,
)
from yani_backend.application.plugins.runtime.base import PluginRuntime as RuntimeAdapter
from yani_backend.application.plugins.runtime.container_runtime import (
    ContainerRuntime,
    ContainerRuntimeConfig,
)
from yani_backend.application.plugins.runtime.declarative_runtime import DeclarativeRuntime
from yani_backend.application.plugins.runtime.mock_runtime import MockRuntime
from yani_backend.application.plugins.runtime.wasm_runtime import WasmRuntime, WasmRuntimeConfig
from yani_backend.application.plugins.schemas import (
    CompatibilityResult,
    InstalledPluginResponse,
    PermissionDecision,
    PermissionReview,
    PluginInstallRequest,
    PluginInstallResponse,
    PluginManifest,
    PluginStatus,
    PluginTrust,
    SignatureStatus,
)
from yani_backend.application.plugins.signing import (
    SigningPolicyConfig,
    SigstoreVerifier,
)
from yani_backend.infrastructure.database.models import InstalledPlugin, PluginPackage
from yani_backend.infrastructure.database.repositories.plugins import SQLAlchemyPluginRepository


class PluginManager:
    """Installation and execution boundary for all plugin types."""

    def __init__(
        self,
        repository: SQLAlchemyPluginRepository,
        *,
        package_root: Path | None = None,
        signing_policy: SigningPolicyConfig | None = None,
        verifier: SigstoreVerifier | None = None,
        container_image: str = "yani-plugin-runner:latest",
        runner_url: str | None = None,
        runner_token: str | None = None,
        event_bus: RedisPluginEventBus | None = None,
    ) -> None:
        self._repository = repository
        self._package_root = (package_root or Path(".")).resolve()
        self._capabilities = CapabilityRegistry()
        self._runtimes: dict[UUID, RuntimeAdapter] = {}
        self._failure_threshold = 3
        self._signing_policy = signing_policy or SigningPolicyConfig(
            require_signature=False, developer_mode=True
        )
        self._verifier = verifier or SigstoreVerifier(self._signing_policy)
        self._container_image = container_image
        self._runner_url = runner_url
        self._runner_token = runner_token
        self._event_bus = event_bus

    async def _publish_event(
        self, event_type: str, user_id: UUID, *, plugin_id: str, status: str
    ) -> None:
        if self._event_bus is None:
            return
        from uuid import uuid4

        await self._event_bus.enqueue(
            PluginEventEnvelope(
                event_id=uuid4(),
                event_type=event_type,
                user_id=user_id,
                idempotency_key=f"{event_type}:{plugin_id}:{status}:{user_id}",
                payload={"plugin_id": plugin_id, "status": status},
            )
        )

    @staticmethod
    def _decode_package(value: str | None) -> bytes | None:
        if value is None:
            return None
        try:
            return base64.b64decode(value, validate=True)
        except Exception as exc:
            raise PluginPackageError("package payload is not valid base64") from exc

    @staticmethod
    def _manifest_response(
        manifest: PluginManifest,
        *,
        preview: bool,
        trust: PluginTrust,
        signature: SignatureStatus,
        compatibility: CompatibilityResult,
        permissions: PermissionReview,
        status: PluginStatus,
        message: str,
        dependencies: list[Any] | None = None,
        conflicts: list[str] | None = None,
    ) -> PluginInstallResponse:
        return PluginInstallResponse(
            preview=preview,
            plugin_id=manifest.plugin_id,
            manifest=manifest,
            trust_level=trust,
            signature_status=signature,
            compatibility=compatibility,
            permission_review=permissions,
            dependencies=dependencies or manifest.dependencies,
            conflicts=conflicts or manifest.conflicts,
            status=status,
            message=message,
        )

    async def preview(self, user_id: UUID, request: PluginInstallRequest) -> PluginInstallResponse:
        del user_id
        manifest = parse_manifest(request.manifest)
        package = self._decode_package(request.package_base64)
        if package is None:
            if self._signing_policy.require_signature and not self._signing_policy.developer_mode:
                raise PluginVerificationError("production installation requires a signed package")
            if request.source != "local" or not self._signing_policy.developer_mode:
                raise PluginVerificationError(
                    "unsigned packages are accepted only for local development"
                )
            signature = SignatureStatus.UNSIGNED
            trust = PluginTrust.LOCAL_DEVELOPMENT
        else:
            validate_package(
                package,
                expected_checksum=manifest.integrity.get("checksum"),
                signature=None,
            )
            bundle = manifest.integrity.get("signature_bundle") or manifest.integrity.get(
                "signature"
            )
            verification = self._verifier.verify_detailed(package, request.manifest, bundle)
            if not verification.verified:
                raise PluginVerificationError(verification.reason)
            if bundle is None:
                signature = SignatureStatus.UNSIGNED
                trust = PluginTrust.LOCAL_DEVELOPMENT
            else:
                signature = SignatureStatus.VERIFIED
                trust = PluginTrust.VERIFIED
        compatibility = check_compatibility(manifest)
        permissions = review_permissions(manifest, request.decisions)
        return self._manifest_response(
            manifest,
            preview=True,
            trust=trust,
            signature=signature,
            compatibility=compatibility,
            permissions=permissions,
            status=PluginStatus.PENDING_REVIEW,
            message=(
                "Review compatibility, permissions, dependencies, and conflicts before approval."
            ),
        )

    async def install(self, user_id: UUID, request: PluginInstallRequest) -> PluginInstallResponse:
        preview = await self.preview(user_id, request)
        if not preview.compatibility.compatible:
            return preview.model_copy(
                update={
                    "status": PluginStatus.INCOMPATIBLE,
                    "message": "Installation blocked by compatibility checks.",
                }
            )
        if preview.permission_review.forbidden:
            raise PluginError("installation blocked by forbidden permission request")
        if not request.approved:
            return preview
        required_not_allowed = [
            item.name
            for item in preview.manifest.permissions
            if item.required
            and preview.permission_review.decisions.get(item.name) is not PermissionDecision.ALLOW
        ]
        if required_not_allowed:
            raise PluginPermissionError("required plugin permissions need explicit approval")
        existing = await self._repository.get(preview.plugin_id, user_id)
        if existing is not None and existing[0].status not in {
            PluginStatus.REMOVED.value,
            PluginStatus.QUARANTINED.value,
        }:
            raise PluginConflictError("plugin is already installed for this user")
        manifest = preview.manifest
        installed_versions = {
            package.plugin_id: package.version
            for _, package in await self._repository.list(user_id)
            if package.plugin_id != manifest.plugin_id
        }
        dependency_plan = resolve_dependencies(manifest, installed_versions)
        if dependency_plan.unresolved:
            raise PluginConflictError("unresolved plugin dependencies")
        if dependency_plan.conflicts:
            raise PluginConflictError("plugin conflicts with an installed package")
        package_bytes = self._decode_package(request.package_base64)
        package_path: Path | None = None
        temporary_package = None
        if package_bytes is not None:
            temporary_package, extracted = extract_package_to_temp(package_bytes)
            package_path = self._package_root / manifest.plugin_id / manifest.version
            if package_path.exists():
                temporary_package.cleanup()
                raise PluginConflictError("plugin package version is already present")
            package_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(extracted, package_path)
            temporary_package.cleanup()
        checksum = hashlib.sha256(
            package_bytes or json.dumps(request.manifest, sort_keys=True).encode()
        ).hexdigest()
        installed = await self._repository.create(
            user_id,
            manifest.model_dump(mode="json"),
            source=request.source,
            checksum=checksum,
            signature_status=preview.signature_status.value,
            trust_level=preview.trust_level.value,
            enabled=False,
            status=PluginStatus.INSTALLING.value,
        )
        runtime: RuntimeAdapter | None = None
        try:
            if package_bytes is not None:
                bundle = manifest.integrity.get("signature_bundle") or manifest.integrity.get(
                    "signature"
                )
                verification = self._verifier.verify_detailed(
                    package_bytes, request.manifest, bundle
                )
                await self._repository.save_signature_verification(
                    installed.plugin_package_id,
                    verified=verification.verified,
                    reason=verification.reason,
                    verifier_version=self._verifier.version,
                )
                if isinstance(bundle, dict):
                    await self._repository.save_signature(
                        installed.plugin_package_id,
                        bundle=bundle,
                        package_digest=verification.package_digest,
                        status=SignatureStatus.VERIFIED.value,
                        issuer=verification.issuer,
                        subject=verification.subject,
                    )
            for permission in manifest.permissions:
                await self._repository.save_permission(
                    installed.id,
                    user_id,
                    {
                        "capability": permission.name,
                        "scope": permission.scope.value,
                        "decision": preview.permission_review.decisions[permission.name].value,
                        "required": permission.required,
                        "expires_at": None,
                        "revoked_at": None,
                    },
                )
            for capability in manifest.capabilities:
                registration = CapabilityRegistration(
                    capability,
                    manifest.version,
                    installed.id,
                    {},
                    {},
                    tuple(item.name for item in manifest.permissions),
                    priority=0,
                )
                self._capabilities.register(registration)
                await self._repository.save_capability(
                    installed.id,
                    {
                        "capability_name": capability,
                        "capability_version": manifest.version,
                        "input_schema": {},
                        "output_schema": {},
                        "required_permissions": list(registration.required_permissions),
                        "status": "healthy",
                        "metadata_json": {},
                    },
                )
            for dependency in manifest.dependencies:
                await self._repository.save_dependency(
                    installed.id,
                    {
                        "dependency_plugin_id": dependency.plugin_id,
                        "version_constraint": dependency.version_constraint,
                        "required": dependency.required,
                        "status": "satisfied"
                        if dependency.plugin_id in installed_versions
                        else "optional",
                    },
                )
            runtime = self._runtime_for_manifest(manifest, package_path)
            result = await runtime.activate(
                manifest.entrypoint, declarations=manifest.contributions
            )
            if not result.healthy:
                raise PluginStateError(result.safe_error or "plugin activation failed")
            self._runtimes[installed.id] = runtime
            await self._repository.set_status(
                installed.id, user_id, status=PluginStatus.ENABLED.value, enabled=True
            )
            await self._repository.save_health(
                installed.id, "healthy", latency_ms=result.latency_ms
            )
            await self._repository.audit(
                installed.id,
                user_id,
                "installed",
                {"version": manifest.version, "trust_level": preview.trust_level.value},
            )
            await self._publish_event(
                "plugin.installed", user_id, plugin_id=manifest.plugin_id, status="enabled"
            )
        except Exception:
            self._capabilities.disable_plugin(installed.id)
            active_runtime = self._runtimes.pop(installed.id, None)
            if active_runtime is not None:
                await active_runtime.shutdown()
            if runtime is not None and active_runtime is None:
                await runtime.shutdown()
            if package_path is not None and package_path.exists():
                shutil.rmtree(package_path)
            await self._repository.set_status(
                installed.id, user_id, status=PluginStatus.FAILED.value, enabled=False
            )
            raise
        return preview.model_copy(
            update={
                "preview": False,
                "status": PluginStatus.ENABLED,
                "message": "Plugin installed and health-checked.",
            }
        )

    def _runtime_for_manifest(
        self, manifest: PluginManifest, package_path: Path | None
    ) -> RuntimeAdapter:
        if manifest.runtime.value == "declarative":
            return DeclarativeRuntime()
        if manifest.runtime.value == "process" and package_path is not None:
            from yani_backend.application.plugins.runtime.process_runtime import ProcessRuntime

            return ProcessRuntime(root=package_path)
        if manifest.runtime.value == "container" and package_path is not None:
            return ContainerRuntime(
                ContainerRuntimeConfig(
                    image=self._container_image,
                    package_root=package_path,
                    runner_url=self._runner_url,
                    runner_token=self._runner_token,
                )
            )
        if manifest.runtime.value == "wasm" and package_path is not None:
            return WasmRuntime(WasmRuntimeConfig(package_root=package_path))
        # Container/WASM adapters are opt-in and must be injected by a deployment
        # that can provide the required isolation; never silently run them locally.
        return MockRuntime(healthy=False)

    def _register_capabilities(self, installed_id: UUID, manifest: PluginManifest) -> None:
        for capability in manifest.capabilities:
            self._capabilities.register(
                CapabilityRegistration(
                    capability,
                    manifest.version,
                    installed_id,
                    {},
                    {},
                    tuple(item.name for item in manifest.permissions),
                    priority=0,
                )
            )

    async def update(
        self, plugin_id: str, user_id: UUID, request: PluginInstallRequest
    ) -> PluginInstallResponse:
        """Install a verified newer package while retaining a rollback point."""
        preview = await self.preview(user_id, request)
        if preview.plugin_id != plugin_id:
            raise PluginConflictError("update package does not match the installed plugin")
        if not preview.compatibility.compatible:
            return preview.model_copy(
                update={
                    "status": PluginStatus.INCOMPATIBLE,
                    "message": "Update blocked by compatibility checks.",
                }
            )
        if not request.approved:
            return preview
        installed, old_package = await self._get(plugin_id, user_id)
        old_manifest = parse_manifest(old_package.manifest)
        old_permissions = {item.name for item in old_manifest.permissions}
        new_permissions = {item.name for item in preview.manifest.permissions} - old_permissions
        if any(request.decisions.get(name) != PermissionDecision.ALLOW for name in new_permissions):
            raise PluginError("new plugin permissions require explicit approval")
        package_bytes = self._decode_package(request.package_base64)
        checksum = hashlib.sha256(
            package_bytes or json.dumps(request.manifest, sort_keys=True).encode()
        ).hexdigest()
        package_path: Path | None = None
        if package_bytes is not None:
            temporary, extracted = extract_package_to_temp(package_bytes)
            package_path = self._package_root / preview.plugin_id / preview.manifest.version
            if package_path.exists():
                temporary.cleanup()
                raise PluginConflictError("plugin package version is already present")
            package_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(extracted, package_path)
            temporary.cleanup()
        await self._repository.replace_package(
            installed.id,
            user_id,
            preview.manifest.model_dump(mode="json"),
            source=request.source,
            checksum=checksum,
            signature_status=preview.signature_status.value,
            trust_level=preview.trust_level.value,
        )
        existing_permission_names = {
            grant.capability
            for grant in await self._repository.list_permissions(installed.id, user_id)
        }
        for permission in preview.manifest.permissions:
            if permission.name not in existing_permission_names:
                await self._repository.save_permission(
                    installed.id,
                    user_id,
                    {
                        "capability": permission.name,
                        "scope": permission.scope.value,
                        "decision": preview.permission_review.decisions[permission.name].value,
                        "required": permission.required,
                        "expires_at": None,
                        "revoked_at": None,
                    },
                )
        await self._repository.update_permissions(
            installed.id,
            user_id,
            {
                name: decision.value
                for name, decision in preview.permission_review.decisions.items()
            },
        )
        for capability in preview.manifest.capabilities:
            await self._repository.save_capability(
                installed.id,
                {
                    "capability_name": capability,
                    "capability_version": preview.manifest.version,
                    "input_schema": {},
                    "output_schema": {},
                    "required_permissions": [item.name for item in preview.manifest.permissions],
                    "status": "healthy",
                    "metadata_json": {},
                },
            )
        runtime = self._runtimes.pop(installed.id, None)
        if runtime is not None:
            await runtime.shutdown()
        self._capabilities.disable_plugin(installed.id)
        try:
            next_runtime = self._runtime_for_manifest(preview.manifest, package_path)
            result = await next_runtime.activate(
                preview.manifest.entrypoint, declarations=preview.manifest.contributions
            )
            if not result.healthy:
                raise PluginStateError(result.safe_error or "updated plugin failed health check")
            self._register_capabilities(installed.id, preview.manifest)
            self._runtimes[installed.id] = next_runtime
            await self._repository.set_status(
                installed.id, user_id, status=PluginStatus.ENABLED.value, enabled=True
            )
            await self._repository.save_health(
                installed.id, "healthy", latency_ms=result.latency_ms
            )
            await self._repository.audit(
                installed.id, user_id, "updated", {"version": preview.manifest.version}
            )
            await self._publish_event(
                "plugin.updated", user_id, plugin_id=preview.plugin_id, status="enabled"
            )
        except Exception:
            await self._repository.attach_package(installed.id, user_id, old_package)
            if package_path is not None and package_path.exists():
                shutil.rmtree(package_path)
            await self._repository.set_status(
                installed.id,
                user_id,
                status=PluginStatus.ROLLBACK_REQUIRED.value,
                enabled=False,
            )
            await self._repository.audit(installed.id, user_id, "update_failed", {})
            raise
        return preview.model_copy(
            update={
                "preview": False,
                "status": PluginStatus.ENABLED,
                "message": "Plugin updated and health-checked.",
            }
        )

    async def rollback(self, plugin_id: str, user_id: UUID) -> InstalledPluginResponse:
        installed, package = await self._get(plugin_id, user_id)
        if not installed.previous_version:
            raise PluginStateError("no previous verified plugin version is available for rollback")
        previous = await self._repository.package_for_version(plugin_id, installed.previous_version)
        if previous is None:
            raise PluginStateError("previous plugin package is not available for rollback")
        current_runtime = self._runtimes.pop(installed.id, None)
        if current_runtime is not None:
            await current_runtime.shutdown()
        self._capabilities.disable_plugin(installed.id)
        await self._repository.attach_package(installed.id, user_id, previous)
        manifest = parse_manifest(previous.manifest)
        runtime = self._runtime_for_manifest(
            manifest,
            self._package_root / manifest.plugin_id / manifest.version,
        )
        result = await runtime.activate(manifest.entrypoint, declarations=manifest.contributions)
        if not result.healthy:
            await self._repository.attach_package(installed.id, user_id, package)
            raise PluginStateError(
                result.safe_error or "previous plugin version failed health check"
            )
        self._register_capabilities(installed.id, manifest)
        self._runtimes[installed.id] = runtime
        await self._repository.set_status(
            installed.id, user_id, status=PluginStatus.ENABLED.value, enabled=True
        )
        await self._repository.audit(
            installed.id, user_id, "rolled_back", {"version": previous.version}
        )
        await self._publish_event(
            "plugin.rolled_back", user_id, plugin_id=plugin_id, status="enabled"
        )
        return next(item for item in await self.list(user_id) if item.plugin_id == plugin_id)

    async def list(self, user_id: UUID) -> tuple[InstalledPluginResponse, ...]:
        rows = await self._repository.list(user_id)
        responses: list[InstalledPluginResponse] = []
        for installed, package in rows:
            permissions = [
                grant.__dict__
                for grant in await self._repository.list_permissions(installed.id, user_id)
            ]
            for item in permissions:
                item.pop("_sa_instance_state", None)
            capabilities = [
                item.capability_name
                for item in await self._repository.list_capabilities(installed.id, user_id)
            ]
            responses.append(
                InstalledPluginResponse(
                    id=installed.id,
                    plugin_id=package.plugin_id,
                    name=package.name,
                    version=package.version,
                    publisher=package.publisher_name,
                    status=PluginStatus(installed.status),
                    enabled=installed.enabled,
                    trust_level=PluginTrust(package.trust_level),
                    signature_status=SignatureStatus(package.signature_status),
                    capabilities=capabilities,
                    permissions=permissions,
                    last_health_check_at=installed.last_health_check_at,
                    failure_count=installed.failure_count,
                    crash_count=installed.crash_count,
                    quarantined_at=installed.quarantined_at,
                )
            )
        return tuple(responses)

    async def _get(self, plugin_id: str, user_id: UUID) -> tuple[InstalledPlugin, PluginPackage]:
        row = await self._repository.get(plugin_id, user_id)
        if row is None:
            raise ResourceNotFoundError("Plugin", plugin_id)
        return row

    async def set_enabled(
        self, plugin_id: str, user_id: UUID, enabled: bool
    ) -> InstalledPluginResponse:
        installed, package = await self._get(plugin_id, user_id)
        if installed.status == PluginStatus.QUARANTINED.value and enabled:
            raise PluginStateError("quarantined plugin requires review before reactivation")
        if enabled and installed.id not in self._runtimes:
            manifest = parse_manifest(package.manifest)
            runtime = self._runtime_for_manifest(
                manifest,
                self._package_root / manifest.plugin_id / manifest.version,
            )
            result = await runtime.activate(
                str(package.manifest.get("entrypoint", "plugin.json")),
                declarations=dict(package.manifest.get("contributions", {})),
            )
            if not result.healthy:
                raise PluginStateError(result.safe_error or "plugin health check failed")
            self._register_capabilities(installed.id, parse_manifest(package.manifest))
            self._runtimes[installed.id] = runtime
        if not enabled and installed.id in self._runtimes:
            await self._runtimes.pop(installed.id).shutdown()
            self._capabilities.disable_plugin(installed.id)
        await self._repository.set_status(
            installed.id,
            user_id,
            status=PluginStatus.ENABLED.value if enabled else PluginStatus.DISABLED.value,
            enabled=enabled,
        )
        await self._repository.audit(
            installed.id, user_id, "enabled" if enabled else "disabled", {}
        )
        return next(item for item in await self.list(user_id) if item.plugin_id == plugin_id)

    async def uninstall(self, plugin_id: str, user_id: UUID, *, delete_data: bool = False) -> None:
        installed, _ = await self._get(plugin_id, user_id)
        runtime = self._runtimes.pop(installed.id, None)
        if runtime is not None:
            await runtime.shutdown()
        self._capabilities.disable_plugin(installed.id)
        await self._repository.set_status(
            installed.id, user_id, status=PluginStatus.REMOVED.value, enabled=False
        )
        await self._repository.audit(
            installed.id, user_id, "uninstalled", {"delete_plugin_data": delete_data}
        )
        await self._publish_event(
            "plugin.uninstalled", user_id, plugin_id=plugin_id, status="removed"
        )

    async def set_permissions(
        self, plugin_id: str, user_id: UUID, decisions: dict[str, PermissionDecision]
    ) -> InstalledPluginResponse:
        installed, package = await self._get(plugin_id, user_id)
        manifest = parse_manifest(package.manifest)
        review = review_permissions(
            manifest, {str(name): value for name, value in decisions.items()}
        )
        if review.forbidden:
            raise PluginError("permission update contains a forbidden permission")
        await self._repository.update_permissions(
            installed.id,
            user_id,
            {name: decision.value for name, decision in review.decisions.items()},
        )
        await self._repository.audit(
            installed.id,
            user_id,
            "permissions_updated",
            {"permission_count": len(review.decisions)},
        )
        return next(item for item in await self.list(user_id) if item.plugin_id == plugin_id)

    async def quarantine(self, plugin_id: str, user_id: UUID, reason: str) -> None:
        installed, _ = await self._get(plugin_id, user_id)
        self._capabilities.disable_plugin(installed.id)
        await self._repository.set_status(
            installed.id, user_id, status=PluginStatus.QUARANTINED.value, enabled=False
        )
        await self._repository.audit(installed.id, user_id, "quarantined", {"reason": reason[:300]})
        await self._publish_event(
            "plugin.quarantined", user_id, plugin_id=plugin_id, status="quarantined"
        )

    async def record_failure(self, plugin_id: str, user_id: UUID, reason: str) -> None:
        installed, _ = await self._get(plugin_id, user_id)
        await self._repository.save_health(installed.id, "failed", error=reason[:300])
        if installed.failure_count + 1 >= self._failure_threshold:
            await self.quarantine(plugin_id, user_id, "repeated health failures")
