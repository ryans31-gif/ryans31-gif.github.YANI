"""Offline contract tests for the production S3 and KMS adapters."""

from pathlib import Path
from typing import Any

import pytest

from yani_backend.application.operations.backups.object_backup import ObjectStorageBackupAdapter
from yani_backend.application.secrets.aws_kms import AwsKmsProvider
from yani_backend.application.storage.aws_s3 import AwsS3Storage
from yani_backend.application.storage.local import LocalObjectStorage


class _Body:
    def __init__(self, content: bytes) -> None:
        self._content = content
        self._offset = 0

    def read(self, amount: int = -1) -> bytes:
        if amount < 0:
            amount = len(self._content)
        value = self._content[self._offset : self._offset + amount]
        self._offset += len(value)
        return value


class _FakeS3:
    def __init__(self) -> None:
        self.objects: dict[str, dict[str, Any]] = {}
        self.last_put: dict[str, Any] = {}

    def put_object(self, **kwargs: Any) -> None:
        self.last_put = kwargs
        self.objects[kwargs["Key"]] = {
            "Body": bytes(kwargs["Body"]),
            "Metadata": kwargs["Metadata"],
            "ContentType": kwargs["ContentType"],
        }

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        del Bucket
        item = self.objects[Key]
        return {**item, "Body": _Body(item["Body"])}

    def head_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        del Bucket
        item = self.objects[Key]
        return {
            "Metadata": item["Metadata"],
            "ContentLength": len(item["Body"]),
            "ContentType": item["ContentType"],
        }

    def delete_object(self, *, Bucket: str, Key: str) -> None:
        del Bucket
        self.objects.pop(Key, None)

    def head_bucket(self, *, Bucket: str) -> None:
        del Bucket

    def generate_presigned_url(
        self, operation: str, *, Params: dict[str, str], ExpiresIn: int
    ) -> str:
        return f"https://example.test/{operation}/{Params['Key']}?expires={ExpiresIn}"


class _FakeKms:
    def describe_key(self, *, KeyId: str) -> dict[str, Any]:
        return {"KeyMetadata": {"KeyId": KeyId, "Arn": "arn:aws:kms:test", "KeyState": "Enabled"}}

    def get_key_rotation_status(self, *, KeyId: str) -> dict[str, bool]:
        del KeyId
        return {"KeyRotationEnabled": True}


@pytest.mark.asyncio
async def test_s3_upload_is_scoped_kms_encrypted_and_checksummed() -> None:
    client = _FakeS3()
    storage = AwsS3Storage(
        bucket="yani-staging",
        region="us-east-1",
        kms_key_id="arn:aws:kms:test",
        environment="staging",
        client=client,
    )
    key = storage.scoped_key("project-1", "docs/readme.md")
    metadata = await storage.upload(key, b"hello", content_type="text/markdown")
    assert metadata.checksum
    assert client.last_put["ServerSideEncryption"] == "aws:kms"
    assert client.last_put["SSEKMSKeyId"] == "arn:aws:kms:test"
    assert await storage.download(key) == b"hello"
    assert (await storage.metadata(key)).size_bytes == 5
    assert (await storage.presigned_url(key)).startswith("https://example.test/")
    assert await storage.health_check() == {
        "status": "ready",
        "provider": "s3",
        "encryption": "aws:kms",
    }
    with pytest.raises(ValueError):
        storage.scoped_key("project-1", "../secret")
    with pytest.raises(PermissionError):
        await storage.download("production/project-1/private")


@pytest.mark.asyncio
async def test_kms_health_reports_enabled_rotation() -> None:
    provider = AwsKmsProvider(key_id="key-1", region="us-east-1", client=_FakeKms())
    status = await provider.describe()
    assert status.state == "Enabled"
    assert status.rotation_enabled is True
    assert (await provider.health_check())["status"] == "ready"


@pytest.mark.asyncio
async def test_object_backup_manifest_is_checksummed(tmp_path: Path) -> None:
    storage = LocalObjectStorage(tmp_path / "objects")
    backup = ObjectStorageBackupAdapter(storage, project_id="project-1")
    artifact = await backup.create("staging")
    assert artifact.checksum
    assert await backup.verify(artifact.reference, artifact.checksum)
    assert not await backup.verify(artifact.reference, "0" * 64)
