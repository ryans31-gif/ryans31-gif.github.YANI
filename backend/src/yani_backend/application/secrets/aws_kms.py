"""AWS KMS key health and policy adapter.

The adapter deliberately exposes metadata and health only.  It never returns
plaintext data keys and never logs key material.
"""

import asyncio
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class KmsKeyStatus:
    key_id: str
    arn: str
    state: str
    rotation_enabled: bool


class AwsKmsProvider:
    def __init__(self, *, key_id: str, region: str, client: Any | None = None) -> None:
        if not key_id:
            raise ValueError("a customer-managed KMS key reference is required")
        self.key_id = key_id
        self.region = region
        if client is None:
            try:
                import boto3  # type: ignore[import-untyped]
                from botocore.config import Config  # type: ignore[import-untyped]
            except ImportError as exc:  # pragma: no cover - deployment-only dependency
                raise RuntimeError("boto3 is required for AWS KMS") from exc
            client = boto3.client(
                "kms",
                region_name=region,
                config=Config(connect_timeout=5, read_timeout=10, retries={"max_attempts": 3}),
            )
        self._client = client

    async def describe(self) -> KmsKeyStatus:
        response = await asyncio.to_thread(self._client.describe_key, KeyId=self.key_id)
        metadata = response["KeyMetadata"]
        rotation = await asyncio.to_thread(self._client.get_key_rotation_status, KeyId=self.key_id)
        return KmsKeyStatus(
            key_id=str(metadata["KeyId"]),
            arn=str(metadata["Arn"]),
            state=str(metadata["KeyState"]),
            rotation_enabled=bool(rotation.get("KeyRotationEnabled", False)),
        )

    async def health_check(self) -> dict[str, str]:
        try:
            status = await self.describe()
        except Exception as exc:
            return {"status": "unavailable", "provider": "aws-kms", "error": type(exc).__name__}
        if status.state != "Enabled":
            return {"status": "unavailable", "provider": "aws-kms", "state": status.state}
        return {
            "status": "ready",
            "provider": "aws-kms",
            "key_id": status.key_id,
            "rotation": "enabled" if status.rotation_enabled else "disabled",
        }
