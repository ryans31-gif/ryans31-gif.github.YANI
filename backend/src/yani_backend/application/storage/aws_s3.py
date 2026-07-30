"""AWS S3 object storage with bounded, authorization-friendly key handling.

The AWS SDK is imported only when this adapter is constructed.  This keeps the
test and local profiles dependency-light while making the production contract
explicit: credentials are resolved by the AWS SDK's workload identity chain,
never returned by the application.
"""

import asyncio
import hashlib
from collections.abc import AsyncIterator, Mapping
from typing import Any, cast

from yani_backend.application.storage.base import ObjectMetadata


class AwsS3Storage:
    """S3 adapter using SSE-KMS and environment/project object namespaces."""

    def __init__(
        self,
        *,
        bucket: str,
        region: str,
        kms_key_id: str,
        environment: str,
        prefix: str = "",
        max_upload_bytes: int = 50 * 1024 * 1024,
        endpoint_url: str | None = None,
        client: Any | None = None,
    ) -> None:
        if not bucket or not region or not kms_key_id:
            raise ValueError("bucket, region, and customer-managed kms_key_id are required")
        self.bucket = bucket
        self.region = region
        self.kms_key_id = kms_key_id
        self.prefix = self._segment(prefix, "prefix") if prefix else ""
        self.environment = self._segment(environment, "environment")
        self.max_upload_bytes = max_upload_bytes
        if client is None:
            try:
                import boto3  # type: ignore[import-untyped]
                from botocore.config import Config  # type: ignore[import-untyped]
            except ImportError as exc:  # pragma: no cover - exercised in deployment images
                raise RuntimeError("boto3 is required for AWS S3 storage") from exc
            client = boto3.client(
                "s3",
                region_name=region,
                endpoint_url=endpoint_url,
                config=Config(
                    connect_timeout=5,
                    read_timeout=30,
                    retries={"max_attempts": 3, "mode": "adaptive"},
                ),
            )
        self._client = client

    @staticmethod
    def _segment(value: str, name: str) -> str:
        if not value or value in {".", ".."} or value.startswith("/") or "\\" in value:
            raise ValueError(f"invalid {name} path segment")
        if any(part in {"", ".", ".."} for part in value.split("/")):
            raise ValueError(f"invalid {name} path segment")
        return value

    def scoped_key(self, project_id: str, relative_path: str) -> str:
        project = self._segment(project_id, "project")
        relative = self._segment(relative_path, "object")
        namespace = f"{self.prefix}/" if self.prefix else ""
        return f"{namespace}{self.environment}/{project}/{relative}"

    def _validate_key(self, key: str) -> str:
        parts = key.split("/")
        if not parts or any(part in {"", ".", ".."} for part in parts):
            raise ValueError("object key contains an invalid path segment")
        if key.startswith("/") or "\\" in key:
            raise ValueError("object key must be a relative POSIX path")
        expected = ([self.prefix] if self.prefix else []) + [self.environment]
        if parts[: len(expected)] != expected:
            raise PermissionError("object key is outside the active environment")
        return key

    async def upload(
        self,
        key: str,
        content: bytes,
        *,
        content_type: str = "application/octet-stream",
    ) -> ObjectMetadata:
        key = self._validate_key(key)
        if len(content) > self.max_upload_bytes:
            raise ValueError("object exceeds the configured upload limit")
        digest = hashlib.sha256(content).hexdigest()
        await asyncio.to_thread(
            self._client.put_object,
            Bucket=self.bucket,
            Key=key,
            Body=content,
            ContentType=content_type,
            Metadata={"sha256": digest},
            ServerSideEncryption="aws:kms",
            SSEKMSKeyId=self.kms_key_id,
        )
        return ObjectMetadata(key, digest, len(content), content_type)

    async def download(self, key: str) -> bytes:
        key = self._validate_key(key)
        response = await asyncio.to_thread(self._client.get_object, Bucket=self.bucket, Key=key)
        body = response["Body"]
        content = await asyncio.to_thread(body.read, self.max_upload_bytes + 1)
        if len(content) > self.max_upload_bytes:
            raise ValueError("object exceeds the configured download limit")
        expected = (response.get("Metadata") or {}).get("sha256")
        if expected and hashlib.sha256(content).hexdigest() != expected:
            raise ValueError("object checksum verification failed")
        return cast(bytes, content)

    async def download_stream(
        self, key: str, *, chunk_size: int = 1024 * 1024
    ) -> AsyncIterator[bytes]:
        key = self._validate_key(key)
        response = await asyncio.to_thread(self._client.get_object, Bucket=self.bucket, Key=key)
        body = response["Body"]
        received = 0
        digest = hashlib.sha256()
        expected = (response.get("Metadata") or {}).get("sha256")
        try:
            while True:
                chunk = await asyncio.to_thread(body.read, chunk_size)
                if not chunk:
                    break
                received += len(chunk)
                if received > self.max_upload_bytes:
                    raise ValueError("object exceeds the configured download limit")
                digest.update(chunk)
                yield chunk
            if expected and digest.hexdigest() != expected:
                raise ValueError("object checksum verification failed")
        finally:
            close = getattr(body, "close", None)
            if callable(close):
                await asyncio.to_thread(close)

    async def metadata(self, key: str) -> ObjectMetadata:
        key = self._validate_key(key)
        response = await asyncio.to_thread(self._client.head_object, Bucket=self.bucket, Key=key)
        metadata = response.get("Metadata") or {}
        return ObjectMetadata(
            key=key,
            checksum=str(metadata.get("sha256", "")),
            size_bytes=int(response.get("ContentLength", 0)),
            content_type=str(response.get("ContentType", "application/octet-stream")),
        )

    async def exists(self, key: str) -> bool:
        try:
            await self.metadata(key)
        except Exception as exc:
            response = getattr(exc, "response", None)
            error = response.get("Error", {}) if isinstance(response, Mapping) else {}
            error_code = str(error.get("Code", "")) if isinstance(error, Mapping) else ""
            if error_code in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise
        return True

    async def delete(self, key: str) -> None:
        key = self._validate_key(key)
        await asyncio.to_thread(self._client.delete_object, Bucket=self.bucket, Key=key)

    async def presigned_url(self, key: str, *, expires_seconds: int = 300) -> str:
        key = self._validate_key(key)
        if not 1 <= expires_seconds <= 3600:
            raise ValueError("presigned URL lifetime must be between 1 and 3600 seconds")
        return str(
            await asyncio.to_thread(
                self._client.generate_presigned_url,
                "get_object",
                Params={"Bucket": self.bucket, "Key": key},
                ExpiresIn=expires_seconds,
            )
        )

    async def health_check(self) -> dict[str, str]:
        try:
            await asyncio.to_thread(self._client.head_bucket, Bucket=self.bucket)
        except Exception as exc:
            return {"status": "unavailable", "provider": "s3", "error": type(exc).__name__}
        return {"status": "ready", "provider": "s3", "encryption": "aws:kms"}
