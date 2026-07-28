"""Private TUF-compatible catalog metadata and offline verification."""

import base64
import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any

from yani_backend.application.plugins.exceptions import PluginVerificationError


def _canonical(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _expires(days: int = 7) -> str:
    return (datetime.now(UTC) + timedelta(days=days)).isoformat()


class CatalogSigner:
    def __init__(self, private_key: Any, key_id: str) -> None:
        self.private_key = private_key
        self.key_id = key_id

    def sign(self, role: str, signed: dict[str, Any]) -> dict[str, Any]:
        signed = {**signed, "_type": role}
        signature = self.private_key.sign(_canonical(signed))
        return {
            "signed": signed,
            "signatures": {self.key_id: {"sig": base64.b64encode(signature).decode("ascii")}},
        }


class CatalogVerifier:
    """Verify role signatures, expiry, monotonic versions, and target metadata."""

    def __init__(self, public_keys: dict[str, bytes]) -> None:
        self.public_keys = public_keys

    def verify_document(
        self,
        document: dict[str, Any],
        *,
        role: str,
        now: datetime | None = None,
        previous_version: int | None = None,
    ) -> dict[str, Any]:
        signed = document.get("signed")
        signatures = document.get("signatures")
        if not isinstance(signed, dict) or not isinstance(signatures, dict):
            raise PluginVerificationError("catalog metadata is malformed")
        if signed.get("_type") != role:
            raise PluginVerificationError("catalog role mismatch")
        if previous_version is not None and int(signed.get("version", 0)) <= previous_version:
            raise PluginVerificationError("catalog metadata version is not newer")
        expires = signed.get("expires")
        try:
            expiry = datetime.fromisoformat(str(expires).replace("Z", "+00:00"))
        except ValueError as exc:
            raise PluginVerificationError("catalog expiry is invalid") from exc
        if expiry <= (now or datetime.now(UTC)):
            raise PluginVerificationError("catalog metadata has expired")
        verified = False
        for key_id, signature in signatures.items():
            public = self.public_keys.get(key_id)
            if public is None or not isinstance(signature, dict):
                continue
            try:
                from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

                Ed25519PublicKey.from_public_bytes(public).verify(
                    base64.b64decode(str(signature["sig"]), validate=True), _canonical(signed)
                )
                verified = True
                break
            except Exception:
                continue
        if not verified:
            raise PluginVerificationError("catalog signature verification failed")
        return signed

    def verify_target(self, target: bytes, metadata: dict[str, Any]) -> None:
        length = metadata.get("length")
        digest = (metadata.get("hashes") or {}).get("sha256")
        if length != len(target) or digest != hashlib.sha256(target).hexdigest():
            raise PluginVerificationError("catalog target hash or size mismatch")


class PrivatePluginCatalog:
    """Small private catalog publisher; transport and access control stay external."""

    def __init__(self, signer: CatalogSigner, *, catalog_version: int = 1) -> None:
        self.signer = signer
        self.version = catalog_version
        self.targets: dict[str, dict[str, Any]] = {}
        self.yanked: set[str] = set()

    def publish(
        self,
        plugin_id: str,
        package: bytes,
        *,
        version: str,
        publisher: str,
        release_notes: str = "",
        security_notice: str | None = None,
        manifest: dict[str, Any] | None = None,
    ) -> None:
        self.targets[plugin_id] = {
            "length": len(package),
            "hashes": {"sha256": hashlib.sha256(package).hexdigest()},
            "custom": {
                "version": version,
                "publisher": publisher,
                "release_notes": release_notes,
                "security_notice": security_notice,
                "manifest": manifest,
                "yanked": False,
            },
        }
        self.yanked.discard(plugin_id)
        self.version += 1

    def yank(self, plugin_id: str, reason: str) -> None:
        target = self.targets[plugin_id]
        target["custom"] = {**target["custom"], "yanked": True, "yank_reason": reason}
        self.yanked.add(plugin_id)
        self.version += 1

    def metadata(self) -> dict[str, dict[str, Any]]:
        expires = _expires()
        from cryptography.hazmat.primitives import serialization

        public_key = self.signer.private_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        root = self.signer.sign(
            "root",
            {
                "version": self.version,
                "expires": expires,
                "keys": {
                    self.signer.key_id: {
                        "keytype": "ed25519",
                        "keyval": {"public": base64.b64encode(public_key).decode("ascii")},
                    }
                },
                "roles": {
                    role: {"keyids": [self.signer.key_id], "threshold": 1}
                    for role in ("root", "targets", "snapshot", "timestamp")
                },
            },
        )
        targets = self.signer.sign(
            "targets",
            {"version": self.version, "expires": expires, "targets": self.targets},
        )
        snapshot = self.signer.sign(
            "snapshot",
            {
                "version": self.version,
                "expires": expires,
                "meta": {"targets.json": {"version": self.version}},
            },
        )
        timestamp = self.signer.sign(
            "timestamp",
            {
                "version": self.version,
                "expires": expires,
                "meta": {"snapshot.json": {"version": self.version}},
            },
        )
        return {"root": root, "targets": targets, "snapshot": snapshot, "timestamp": timestamp}
