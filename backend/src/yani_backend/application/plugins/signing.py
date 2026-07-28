"""Sigstore-compatible package signing and publisher trust boundaries.

The wire format intentionally follows the Cosign blob-bundle shape while keeping
the verifier independent of a Sigstore service. Production deployments provide
OIDC issuer and subject policy through configuration; tests can use the
deterministic verifier or the local Ed25519 signer below.
"""

import base64
import hashlib
import json
from dataclasses import dataclass
from fnmatch import fnmatch
from typing import Any, Protocol

from yani_backend.application.plugins.exceptions import PluginVerificationError


def canonical_manifest_digest(manifest: dict[str, Any]) -> str:
    normalized = dict(manifest)
    integrity = dict(normalized.get("integrity") or {})
    integrity.pop("signature", None)
    integrity.pop("signature_bundle", None)
    normalized["integrity"] = integrity
    payload = json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True, slots=True)
class SigningPolicyConfig:
    require_signature: bool = True
    developer_mode: bool = False
    trusted_issuers: tuple[str, ...] = ()
    trusted_subjects: tuple[str, ...] = ()
    revoked_identities: frozenset[tuple[str, str]] = frozenset()


@dataclass(frozen=True, slots=True)
class SignatureVerificationResult:
    verified: bool
    package_digest: str
    manifest_digest: str
    issuer: str | None = None
    subject: str | None = None
    reason: str = ""
    publisher_verified: bool = False


class PackageSigner(Protocol):
    def sign(self, package: bytes, manifest: dict[str, Any]) -> dict[str, Any]: ...


class Ed25519PackageSigner:
    """Key-backed signer for CI/KMS adapters; private key material never enters DB."""

    def __init__(self, private_key: Any, *, issuer: str, subject: str) -> None:
        self._private_key = private_key
        self._issuer = issuer
        self._subject = subject

    def sign(self, package: bytes, manifest: dict[str, Any]) -> dict[str, Any]:
        try:
            from cryptography.hazmat.primitives import serialization
        except ImportError as exc:  # pragma: no cover - dependency is optional in minimal installs
            raise PluginVerificationError("cryptography is required for package signing") from exc
        package_digest = hashlib.sha256(package).hexdigest()
        manifest_digest = canonical_manifest_digest(manifest)
        signature = self._private_key.sign(bytes.fromhex(package_digest))
        public_key = self._private_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        return {
            "mediaType": "application/vnd.dev.sigstore.bundle+json;version=0.3",
            "package_digest": package_digest,
            "manifest_digest": manifest_digest,
            "certificateIdentity": {"issuer": self._issuer, "subject": self._subject},
            "verificationMaterial": {
                "publicKey": {"content": base64.b64encode(public_key).decode("ascii")}
            },
            "messageSignature": {
                "messageDigest": {"algorithm": "SHA-256", "digest": package_digest},
                "signature": base64.b64encode(signature).decode("ascii"),
            },
        }


class SigstoreVerifier:
    """Verify Cosign-style bundles and enforce configured publisher identity."""

    version = "sigstore-ed25519-v1"

    def __init__(self, policy: SigningPolicyConfig | None = None) -> None:
        self.policy = policy or SigningPolicyConfig()

    @staticmethod
    def _identity(bundle: dict[str, Any]) -> tuple[str | None, str | None]:
        identity = bundle.get("certificateIdentity") or bundle.get("identity") or {}
        return identity.get("issuer"), identity.get("subject")

    @staticmethod
    def _public_key(bundle: dict[str, Any]) -> bytes:
        material = bundle.get("verificationMaterial") or {}
        public_key = material.get("publicKey") or {}
        content = public_key.get("content") or bundle.get("public_key")
        if not isinstance(content, str):
            raise PluginVerificationError("signature bundle has no public key")
        try:
            return base64.b64decode(content, validate=True)
        except Exception as exc:
            raise PluginVerificationError("signature bundle public key is invalid") from exc

    @staticmethod
    def _signature(bundle: dict[str, Any]) -> bytes:
        message = bundle.get("messageSignature") or {}
        value = message.get("signature") or bundle.get("signature")
        if not isinstance(value, str):
            raise PluginVerificationError("signature bundle has no signature")
        try:
            return base64.b64decode(value, validate=True)
        except Exception as exc:
            raise PluginVerificationError("signature bundle signature is invalid") from exc

    def verify_detailed(
        self, package: bytes, manifest: dict[str, Any] | None, bundle: dict[str, Any] | None
    ) -> SignatureVerificationResult:
        package_digest = hashlib.sha256(package).hexdigest()
        manifest_digest = canonical_manifest_digest(manifest) if manifest is not None else ""
        if bundle is None:
            if self.policy.require_signature and not self.policy.developer_mode:
                return SignatureVerificationResult(
                    False, package_digest, manifest_digest, reason="unsigned packages are disabled"
                )
            return SignatureVerificationResult(
                True,
                package_digest,
                manifest_digest,
                reason="unsigned local-development package",
                publisher_verified=False,
            )
        if bundle.get("package_digest") != package_digest:
            return SignatureVerificationResult(
                False, package_digest, manifest_digest, reason="package digest mismatch"
            )
        if manifest is not None and bundle.get("manifest_digest") != manifest_digest:
            return SignatureVerificationResult(
                False, package_digest, manifest_digest, reason="manifest digest mismatch"
            )
        issuer, subject = self._identity(bundle)
        if not issuer or not subject:
            return SignatureVerificationResult(
                False, package_digest, manifest_digest, reason="publisher identity is missing"
            )
        if (issuer, subject) in self.policy.revoked_identities:
            return SignatureVerificationResult(
                False,
                package_digest,
                manifest_digest,
                issuer,
                subject,
                "publisher identity is revoked",
            )
        if self.policy.trusted_issuers and issuer not in self.policy.trusted_issuers:
            return SignatureVerificationResult(
                False,
                package_digest,
                manifest_digest,
                issuer,
                subject,
                "OIDC issuer is not trusted",
            )
        if self.policy.trusted_subjects and not any(
            fnmatch(subject, pattern) for pattern in self.policy.trusted_subjects
        ):
            return SignatureVerificationResult(
                False,
                package_digest,
                manifest_digest,
                issuer,
                subject,
                "publisher identity subject is not trusted",
            )
        try:
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

            Ed25519PublicKey.from_public_bytes(self._public_key(bundle)).verify(
                self._signature(bundle), bytes.fromhex(package_digest)
            )
        except Exception as exc:
            return SignatureVerificationResult(
                False,
                package_digest,
                manifest_digest,
                issuer,
                subject,
                f"signature verification failed: {type(exc).__name__}",
            )
        return SignatureVerificationResult(
            True, package_digest, manifest_digest, issuer, subject, "signature verified", True
        )

    def verify(self, package: bytes, signature: dict[str, object]) -> bool:
        result = self.verify_detailed(package, None, signature)
        return result.verified
