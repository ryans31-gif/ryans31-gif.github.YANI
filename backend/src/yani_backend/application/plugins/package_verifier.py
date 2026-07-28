"""Archive safety and pluggable integrity/signature verification."""

import hashlib
import io
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from yani_backend.application.plugins.exceptions import PluginPackageError, PluginVerificationError
from yani_backend.application.plugins.schemas import PluginTrust, SignatureStatus


@dataclass(frozen=True, slots=True)
class PackageValidation:
    checksum: str
    file_count: int
    total_size: int
    signature_status: SignatureStatus
    trust_level: PluginTrust


class SignatureVerifier(Protocol):
    def verify(self, package: bytes, signature: dict[str, object]) -> bool: ...


class MockSignatureVerifier:
    def verify(self, package: bytes, signature: dict[str, object]) -> bool:
        del package
        return bool(signature.get("valid", False))


def validate_package(
    package: bytes,
    *,
    expected_checksum: str | None = None,
    signature: dict[str, object] | None = None,
    verifier: SignatureVerifier | None = None,
    max_total_size: int = 20_000_000,
    max_file_size: int = 5_000_000,
    max_files: int = 500,
) -> PackageValidation:
    checksum = hashlib.sha256(package).hexdigest()
    if expected_checksum and checksum != expected_checksum:
        raise PluginVerificationError("package checksum does not match manifest")
    if len(package) > max_total_size:
        raise PluginPackageError("package exceeds total size limit")
    try:
        archive = zipfile.ZipFile(io.BytesIO(package))
    except zipfile.BadZipFile as exc:
        raise PluginPackageError("plugin package must be a valid zip archive") from exc
    infos = archive.infolist()
    if len(infos) > max_files:
        raise PluginPackageError("package contains too many files")
    seen: set[str] = set()
    total = 0
    for info in infos:
        normalized = info.filename.replace("\\", "/")
        parts = normalized.split("/")
        if (
            normalized in seen
            or normalized.startswith("/")
            or not normalized
            or parts[0].endswith(":")
            or any(part in {"", ".", ".."} for part in parts)
        ):
            raise PluginPackageError("package contains a duplicate or traversal path")
        seen.add(normalized)
        if info.is_dir():
            continue
        if info.file_size > max_file_size:
            raise PluginPackageError("package file exceeds size limit")
        if info.external_attr >> 16 & 0o170000 == 0o120000:
            raise PluginPackageError("symbolic links are not allowed in plugin packages")
        if normalized.lower().endswith((".exe", ".dll", ".so", ".dylib")):
            raise PluginPackageError("native executable binaries are not allowed")
        total += info.file_size
    if "plugin.json" not in seen:
        raise PluginPackageError("plugin.json must be at the package root")
    if signature is None:
        signature_status = SignatureStatus.UNSIGNED
        trust = PluginTrust.UNTRUSTED
    elif verifier is None or not verifier.verify(package, signature):
        raise PluginVerificationError("plugin signature verification failed")
    else:
        signature_status = SignatureStatus.VERIFIED
        trust = PluginTrust.VERIFIED
    return PackageValidation(checksum, len(infos), total, signature_status, trust)


def extract_package(package: bytes, destination: Path) -> Path:
    """Safely extract a validated package into an isolated directory.

    Extraction is deliberately separate from installation. Callers should create a
    temporary directory and remove it after activation; no archive entry is allowed
    to escape the destination.
    """
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(package)) as archive:
        for info in archive.infolist():
            normalized = info.filename.replace("\\", "/")
            parts = normalized.split("/")
            if (
                not normalized
                or parts[0].endswith(":")
                or any(part in {"", ".", ".."} for part in parts)
            ):
                raise PluginPackageError("package entry is not a safe relative path")
            target = (destination / normalized).resolve()
            if target != destination and destination not in target.parents:
                raise PluginPackageError("package entry escapes extraction directory")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info, "r") as source, target.open("wb") as output:
                output.write(source.read())
    manifest = destination / "plugin.json"
    if not manifest.is_file():
        raise PluginPackageError("plugin.json must be present after extraction")
    return destination


def extract_package_to_temp(package: bytes) -> tuple[tempfile.TemporaryDirectory[str], Path]:
    """Validate and extract a package to a caller-owned temporary directory."""
    validate_package(package)
    temporary = tempfile.TemporaryDirectory(prefix="yani-plugin-")
    try:
        path = extract_package(package, Path(temporary.name))
    except Exception:
        temporary.cleanup()
        raise
    return temporary, path
