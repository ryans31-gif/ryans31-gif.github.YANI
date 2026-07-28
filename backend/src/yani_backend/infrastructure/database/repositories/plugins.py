"""Authorization-scoped plugin persistence adapter."""

import hashlib
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID, uuid4

from sqlalchemy import select

from yani_backend.infrastructure.database import Database
from yani_backend.infrastructure.database.models import (
    InstalledPlugin,
    PackageSignature,
    PluginAuditEvent,
    PluginCapability,
    PluginDependency,
    PluginHealthRecord,
    PluginPackage,
    PluginPermissionGrant,
    SignatureVerification,
)


class SQLAlchemyPluginRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def list(self, user_id: UUID) -> tuple[tuple[InstalledPlugin, PluginPackage], ...]:
        async with self._database.session() as session:
            rows = (
                await session.execute(
                    select(InstalledPlugin, PluginPackage)
                    .join(PluginPackage, PluginPackage.id == InstalledPlugin.plugin_package_id)
                    .where(InstalledPlugin.installed_by_user_id == user_id)
                    .order_by(PluginPackage.name)
                )
            ).all()
            return tuple((row[0], row[1]) for row in rows)

    async def get(
        self, plugin_id: str, user_id: UUID
    ) -> tuple[InstalledPlugin, PluginPackage] | None:
        async with self._database.session() as session:
            row = (
                await session.execute(
                    select(InstalledPlugin, PluginPackage)
                    .join(PluginPackage, PluginPackage.id == InstalledPlugin.plugin_package_id)
                    .where(
                        InstalledPlugin.installed_by_user_id == user_id,
                        PluginPackage.plugin_id == plugin_id,
                        InstalledPlugin.status != "removed",
                    )
                    .order_by(InstalledPlugin.updated_at.desc())
                )
            ).first()
            return (row[0], row[1]) if row is not None else None

    async def find_by_package(
        self, plugin_id: str, version: str, user_id: UUID
    ) -> tuple[InstalledPlugin, PluginPackage] | None:
        async with self._database.session() as session:
            row = (
                await session.execute(
                    select(InstalledPlugin, PluginPackage)
                    .join(PluginPackage, PluginPackage.id == InstalledPlugin.plugin_package_id)
                    .where(
                        InstalledPlugin.installed_by_user_id == user_id,
                        PluginPackage.plugin_id == plugin_id,
                        PluginPackage.version == version,
                    )
                )
            ).first()
            return (row[0], row[1]) if row is not None else None

    async def create(
        self,
        user_id: UUID,
        manifest: dict[str, Any],
        *,
        source: str,
        checksum: str,
        signature_status: str,
        trust_level: str,
        enabled: bool,
        status: str,
    ) -> InstalledPlugin:
        async with self._database.session() as session:
            now = datetime.now(UTC)
            package = PluginPackage(
                id=uuid4(),
                plugin_id=str(manifest["plugin_id"]),
                name=str(manifest["name"]),
                version=str(manifest["version"]),
                publisher_name=str(manifest["publisher"]),
                publisher_verified=trust_level in {"official", "verified"},
                package_source=source,
                package_checksum=checksum,
                manifest=manifest,
                signature_status=signature_status,
                trust_level=trust_level,
                created_at=now,
                updated_at=now,
            )
            installed = InstalledPlugin(
                id=uuid4(),
                plugin_package_id=package.id,
                installed_version=package.version,
                status=status,
                enabled=enabled,
                installed_by_user_id=user_id,
                installed_at=now,
                updated_at=now,
                failure_count=0,
                crash_count=0,
                configuration={},
            )
            session.add_all([package, installed])
            await session.commit()
            await session.refresh(installed)
            return installed

    async def set_status(
        self, installed_id: UUID, user_id: UUID, *, status: str, enabled: bool
    ) -> bool:
        async with self._database.session() as session:
            model = await session.scalar(
                select(InstalledPlugin).where(
                    InstalledPlugin.id == installed_id,
                    InstalledPlugin.installed_by_user_id == user_id,
                )
            )
            if model is None:
                return False
            model.status, model.enabled, model.updated_at = status, enabled, datetime.now(UTC)
            await session.commit()
            return True

    async def replace_package(
        self,
        installed_id: UUID,
        user_id: UUID,
        manifest: dict[str, Any],
        *,
        source: str,
        checksum: str,
        signature_status: str,
        trust_level: str,
    ) -> InstalledPlugin | None:
        """Attach a verified package while retaining the previous package row."""
        async with self._database.session() as session:
            installed = await session.scalar(
                select(InstalledPlugin).where(
                    InstalledPlugin.id == installed_id,
                    InstalledPlugin.installed_by_user_id == user_id,
                )
            )
            if installed is None:
                return None
            now = datetime.now(UTC)
            package = PluginPackage(
                id=uuid4(),
                plugin_id=str(manifest["plugin_id"]),
                name=str(manifest["name"]),
                version=str(manifest["version"]),
                publisher_name=str(manifest["publisher"]),
                publisher_verified=trust_level in {"official", "verified"},
                package_source=source,
                package_checksum=checksum,
                manifest=manifest,
                signature_status=signature_status,
                trust_level=trust_level,
                created_at=now,
                updated_at=now,
            )
            installed.previous_version = installed.installed_version
            installed.plugin_package_id = package.id
            installed.installed_version = package.version
            installed.updated_at = now
            session.add(package)
            await session.commit()
            await session.refresh(installed)
            return installed

    async def find_version(
        self, plugin_id: str, version: str, user_id: UUID
    ) -> tuple[InstalledPlugin, PluginPackage] | None:
        async with self._database.session() as session:
            row = (
                await session.execute(
                    select(InstalledPlugin, PluginPackage)
                    .join(PluginPackage, PluginPackage.id == InstalledPlugin.plugin_package_id)
                    .where(
                        InstalledPlugin.installed_by_user_id == user_id,
                        PluginPackage.plugin_id == plugin_id,
                        PluginPackage.version == version,
                    )
                )
            ).first()
            return (row[0], row[1]) if row is not None else None

    async def package_for_version(self, plugin_id: str, version: str) -> PluginPackage | None:
        async with self._database.session() as session:
            return cast(
                PluginPackage | None,
                await session.scalar(
                    select(PluginPackage).where(
                        PluginPackage.plugin_id == plugin_id,
                        PluginPackage.version == version,
                    )
                ),
            )

    async def attach_package(
        self, installed_id: UUID, user_id: UUID, package: PluginPackage
    ) -> bool:
        async with self._database.session() as session:
            installed = await session.scalar(
                select(InstalledPlugin).where(
                    InstalledPlugin.id == installed_id,
                    InstalledPlugin.installed_by_user_id == user_id,
                )
            )
            if installed is None:
                return False
            installed.plugin_package_id = package.id
            installed.installed_version = package.version
            installed.updated_at = datetime.now(UTC)
            await session.commit()
            return True

    async def save_permission(
        self, installed_id: UUID, user_id: UUID, values: dict[str, Any]
    ) -> None:
        async with self._database.session() as session:
            session.add(
                PluginPermissionGrant(
                    installed_plugin_id=installed_id,
                    granted_by_user_id=user_id,
                    created_at=datetime.now(UTC),
                    **values,
                )
            )
            await session.commit()

    async def list_permissions(
        self, installed_id: UUID, user_id: UUID
    ) -> tuple[PluginPermissionGrant, ...]:
        async with self._database.session() as session:
            rows = await session.scalars(
                select(PluginPermissionGrant)
                .join(InstalledPlugin)
                .where(
                    PluginPermissionGrant.installed_plugin_id == installed_id,
                    InstalledPlugin.installed_by_user_id == user_id,
                )
            )
            return tuple(rows.all())

    async def update_permissions(
        self, installed_id: UUID, user_id: UUID, decisions: dict[str, str]
    ) -> None:
        async with self._database.session() as session:
            rows = (
                await session.scalars(
                    select(PluginPermissionGrant)
                    .join(InstalledPlugin)
                    .where(
                        PluginPermissionGrant.installed_plugin_id == installed_id,
                        InstalledPlugin.installed_by_user_id == user_id,
                    )
                )
            ).all()
            for row in rows:
                decision = decisions.get(row.capability)
                if decision is not None:
                    row.decision = decision
                    row.revoked_at = datetime.now(UTC) if decision == "deny" else None
            await session.commit()

    async def save_capability(self, installed_id: UUID, values: dict[str, Any]) -> None:
        async with self._database.session() as session:
            session.add(
                PluginCapability(
                    installed_plugin_id=installed_id, created_at=datetime.now(UTC), **values
                )
            )
            await session.commit()

    async def list_capabilities(
        self, installed_id: UUID, user_id: UUID
    ) -> tuple[PluginCapability, ...]:
        async with self._database.session() as session:
            rows = await session.scalars(
                select(PluginCapability)
                .join(InstalledPlugin)
                .where(
                    PluginCapability.installed_plugin_id == installed_id,
                    InstalledPlugin.installed_by_user_id == user_id,
                )
            )
            return tuple(rows.all())

    async def save_dependency(self, installed_id: UUID, values: dict[str, Any]) -> None:
        async with self._database.session() as session:
            session.add(
                PluginDependency(
                    installed_plugin_id=installed_id, created_at=datetime.now(UTC), **values
                )
            )
            await session.commit()

    async def save_health(
        self,
        installed_id: UUID,
        status: str,
        *,
        latency_ms: int | None = None,
        error: str | None = None,
    ) -> None:
        async with self._database.session() as session:
            now = datetime.now(UTC)
            session.add(
                PluginHealthRecord(
                    installed_plugin_id=installed_id,
                    status=status,
                    latency_ms=latency_ms,
                    resource_usage={},
                    error_code=None,
                    safe_error_message=error,
                    checked_at=now,
                )
            )
            model = await session.scalar(
                select(InstalledPlugin).where(InstalledPlugin.id == installed_id)
            )
            if model:
                model.last_health_check_at = now
                if status != "healthy":
                    model.failure_count += 1
            await session.commit()

    async def latest_health(self, installed_id: UUID, user_id: UUID) -> PluginHealthRecord | None:
        async with self._database.session() as session:
            return cast(
                PluginHealthRecord | None,
                await session.scalar(
                    select(PluginHealthRecord)
                    .join(InstalledPlugin)
                    .where(
                        PluginHealthRecord.installed_plugin_id == installed_id,
                        InstalledPlugin.installed_by_user_id == user_id,
                    )
                    .order_by(PluginHealthRecord.checked_at.desc())
                ),
            )

    async def audit(
        self, installed_id: UUID, user_id: UUID, event_type: str, details: dict[str, Any]
    ) -> None:
        async with self._database.session() as session:
            session.add(
                PluginAuditEvent(
                    id=uuid4(),
                    installed_plugin_id=installed_id,
                    user_id=user_id,
                    event_type=event_type,
                    safe_details=details,
                    created_at=datetime.now(UTC),
                )
            )
            await session.commit()

    async def save_signature(
        self,
        package_id: UUID,
        *,
        bundle: dict[str, Any],
        package_digest: str,
        status: str,
        issuer: str | None,
        subject: str | None,
    ) -> None:
        async with self._database.session() as session:
            session.add(
                PackageSignature(
                    id=uuid4(),
                    plugin_package_id=package_id,
                    bundle=bundle,
                    bundle_digest=hashlib.sha256(str(bundle).encode("utf-8")).hexdigest(),
                    package_digest=package_digest,
                    issuer=issuer,
                    subject=subject,
                    signature_status=status,
                    created_at=datetime.now(UTC),
                )
            )
            await session.commit()

    async def save_signature_verification(
        self,
        package_id: UUID,
        *,
        verified: bool,
        reason: str,
        verifier_version: str,
    ) -> None:
        async with self._database.session() as session:
            session.add(
                SignatureVerification(
                    id=uuid4(),
                    plugin_package_id=package_id,
                    verified=verified,
                    reason=reason[:1000],
                    verifier_version=verifier_version,
                    checked_at=datetime.now(UTC),
                )
            )
            await session.commit()

    async def list_audit(self, installed_id: UUID, user_id: UUID) -> tuple[PluginAuditEvent, ...]:
        async with self._database.session() as session:
            rows = await session.scalars(
                select(PluginAuditEvent)
                .join(InstalledPlugin)
                .where(
                    PluginAuditEvent.installed_plugin_id == installed_id,
                    InstalledPlugin.installed_by_user_id == user_id,
                )
                .order_by(PluginAuditEvent.created_at.desc())
            )
            return tuple(rows.all())
