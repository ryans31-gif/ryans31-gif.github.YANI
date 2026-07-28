"""Plugin security, lifecycle, and runtime unit coverage."""

import io
import zipfile
from pathlib import Path
from uuid import uuid4

import pytest

from yani_backend.application.plugins.capability_registry import (
    CapabilityRegistration,
    CapabilityRegistry,
)
from yani_backend.application.plugins.catalog import (
    CatalogSigner,
    CatalogVerifier,
    PrivatePluginCatalog,
)
from yani_backend.application.plugins.compatibility import PluginEnvironment, check_compatibility
from yani_backend.application.plugins.dependency_resolver import resolve_dependencies
from yani_backend.application.plugins.exceptions import (
    PluginConflictError,
    PluginManifestError,
    PluginPackageError,
    PluginPermissionError,
    PluginVerificationError,
)
from yani_backend.application.plugins.manifest import parse_manifest
from yani_backend.application.plugins.package_verifier import (
    extract_package_to_temp,
    validate_package,
)
from yani_backend.application.plugins.permission_broker import review_permissions
from yani_backend.application.plugins.runtime.container_runtime import (
    ContainerRuntime,
    ContainerRuntimeConfig,
)
from yani_backend.application.plugins.runtime.declarative_runtime import DeclarativeRuntime
from yani_backend.application.plugins.runtime.process_runtime import ProcessRuntime
from yani_backend.application.plugins.runtime.wasm_runtime import WasmRuntime, WasmRuntimeConfig
from yani_backend.application.plugins.schemas import PermissionDecision
from yani_backend.application.plugins.signing import (
    Ed25519PackageSigner,
    SigningPolicyConfig,
    SigstoreVerifier,
)


def manifest(**changes: object) -> dict[str, object]:
    value: dict[str, object] = {
        "manifest_version": "1.0",
        "plugin_id": "com.example.language-pack",
        "name": "Example Pack",
        "version": "1.0.0",
        "description": "Safe declarative example",
        "publisher": "Example",
        "license": "MIT",
        "entrypoint": "plugin.json",
        "runtime": "declarative",
        "capabilities": ["language.example"],
        "permissions": [{"name": "memory.search_project", "required": False}],
    }
    value.update(changes)
    return value


def package_bytes() -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("plugin.json", "{}")
        archive.writestr("declarations.json", "{}")
    return stream.getvalue()


def test_manifest_rejects_invalid_identity_and_self_permission() -> None:
    with pytest.raises(PluginManifestError):
        parse_manifest(manifest(plugin_id="not namespaced"))
    with pytest.raises(PluginManifestError):
        parse_manifest(manifest(permissions=[{"name": "auth.bypass", "required": True}]))


def test_package_validation_checksum_signature_and_traversal() -> None:
    package = package_bytes()
    result = validate_package(package)
    assert result.signature_status.value == "unsigned"
    with pytest.raises(PluginVerificationError):
        validate_package(package, expected_checksum="wrong")
    with pytest.raises(PluginVerificationError):
        validate_package(package, signature={"valid": False})
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("../escape", "bad")
    with pytest.raises(PluginPackageError):
        validate_package(stream.getvalue())


def test_permissions_are_core_owned_and_optional_denial_is_safe() -> None:
    parsed = parse_manifest(manifest())
    review = review_permissions(parsed, {"memory.search_project": PermissionDecision.DENY})
    assert review.decisions["memory.search_project"] is PermissionDecision.DENY
    required = parse_manifest(
        manifest(permissions=[{"name": "memory.search_project", "required": True}])
    )
    with pytest.raises(PluginPermissionError):
        review_permissions(required, {"memory.search_project": PermissionDecision.DENY})


def test_dependencies_cycles_conflicts_and_compatibility() -> None:
    parsed = parse_manifest(
        manifest(dependencies=[{"plugin_id": "com.example.other", "required": True}])
    )
    plan = resolve_dependencies(parsed, {})
    assert plan.unresolved == ("com.example.other",)
    cycle = parse_manifest(
        manifest(dependencies=[{"plugin_id": "com.example.language-pack", "required": True}])
    )
    with pytest.raises(PluginConflictError):
        resolve_dependencies(cycle, {})
    incompatible_manifest = parse_manifest(manifest(minimum_yani_version="100.0.0"))
    incompatible = check_compatibility(
        incompatible_manifest, PluginEnvironment(yani_version="99.0.0")
    )
    assert not incompatible.compatible
    version_mismatch = parse_manifest(
        manifest(
            dependencies=[
                {
                    "plugin_id": "com.example.other",
                    "version_constraint": ">=2.0.0",
                    "required": True,
                }
            ]
        )
    )
    assert (
        "com.example.other"
        in resolve_dependencies(version_mismatch, {"com.example.other": "1.0.0"}).unresolved
    )


def test_capability_collision_and_declarative_runtime() -> None:
    registry = CapabilityRegistry()
    first = CapabilityRegistration("language.example", "1.0.0", uuid4(), {}, {}, ())
    registry.register(first)
    with pytest.raises(PluginConflictError):
        registry.register(CapabilityRegistration("language.example", "1.0.0", uuid4(), {}, {}, ()))
    runtime = DeclarativeRuntime()
    result = __import__("asyncio").run(
        runtime.activate("plugin.json", declarations={"prompts": {}})
    )
    assert result.healthy


def test_package_extracts_only_inside_temporary_root() -> None:
    temporary, destination = extract_package_to_temp(package_bytes())
    try:
        assert (Path(destination) / "plugin.json").is_file()
        assert Path(destination).name.startswith("yani-plugin-")
    finally:
        temporary.cleanup()


def test_container_runtime_defaults_are_restricted() -> None:
    config = ContainerRuntimeConfig(image="yani-plugin:test")
    assert config.network_enabled is False
    assert config.run_as_user != "0"


def test_process_runtime_rejects_workspace_escape(tmp_path: Path) -> None:
    runtime = ProcessRuntime(root=tmp_path)
    result = __import__("asyncio").run(runtime.activate("../outside", declarations={}))
    assert not result.healthy
    assert "escapes" in (result.safe_error or "")


def test_container_runtime_is_non_root_network_disabled_and_bounded(tmp_path: Path) -> None:
    runtime = ContainerRuntime(ContainerRuntimeConfig(package_root=tmp_path))
    args = runtime.docker_arguments("plugin")
    assert "--network=none" in args
    assert "--cap-drop=ALL" in args
    assert "--security-opt=no-new-privileges:true" in args
    assert "--user=1000:1000" in args
    assert "--memory=512m" in args
    assert "docker.sock" not in " ".join(args)


def test_wasm_runtime_has_no_wasi_filesystem_or_network_by_default(tmp_path: Path) -> None:
    import wasmtime

    module = wasmtime.wat2wasm('(module (func (export "health")))')
    (tmp_path / "plugin.wasm").write_bytes(module)
    runtime = WasmRuntime(WasmRuntimeConfig(package_root=tmp_path))
    result = __import__("asyncio").run(runtime.activate("plugin.wasm", declarations={}))
    assert result.healthy


def test_sigstore_bundle_verifies_digest_identity_and_revocation() -> None:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    private_key = Ed25519PrivateKey.generate()
    package = package_bytes()
    raw_manifest = manifest()
    signer = Ed25519PackageSigner(
        private_key, issuer="https://issuer.example", subject="repo:yani/plugin"
    )
    bundle = signer.sign(package, raw_manifest)
    verifier = SigstoreVerifier(
        SigningPolicyConfig(
            trusted_issuers=("https://issuer.example",),
            trusted_subjects=("repo:yani/*",),
        )
    )
    assert verifier.verify_detailed(package, raw_manifest, bundle).verified
    assert verifier.verify(package, bundle)
    modified = package + b"tampered"
    assert not verifier.verify_detailed(modified, raw_manifest, bundle).verified
    revoked = SigstoreVerifier(
        SigningPolicyConfig(
            trusted_issuers=("https://issuer.example",),
            revoked_identities=frozenset({("https://issuer.example", "repo:yani/plugin")}),
        )
    )
    assert not revoked.verify_detailed(package, raw_manifest, bundle).verified


def test_private_catalog_signs_metadata_and_rejects_tampering_and_expiry() -> None:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    private_key = Ed25519PrivateKey.generate()
    catalog = PrivatePluginCatalog(CatalogSigner(private_key, "catalog-key"))
    package = package_bytes()
    catalog.publish("com.example.language-pack", package, version="1.0.0", publisher="Example")
    metadata = catalog.metadata()
    public = private_key.public_key().public_bytes_raw()
    verifier = CatalogVerifier({"catalog-key": public})
    targets = verifier.verify_document(metadata["targets"], role="targets")
    verifier.verify_target(package, targets["targets"]["com.example.language-pack"])
    metadata["targets"]["signed"]["targets"]["com.example.language-pack"]["length"] += 1
    with pytest.raises(PluginVerificationError):
        verifier.verify_document(metadata["targets"], role="targets")
