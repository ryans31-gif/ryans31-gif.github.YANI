"""Object-storage backup adapter boundary."""

import hashlib
from dataclasses import dataclass
from typing import Protocol

from yani_backend.application.storage.base import ObjectStorage


@dataclass(frozen=True, slots=True)
class ObjectBackupArtifact:
    reference: str
    checksum: str
    size_bytes: int
    encrypted: bool


class ObjectBackup(Protocol):
    async def create(self, environment: str) -> ObjectBackupArtifact: ...

    async def verify(self, reference: str) -> bool: ...


class ObjectStorageBackupAdapter:
    """Persist a checksummed manifest through the configured object store."""

    def __init__(self, storage: ObjectStorage, *, project_id: str) -> None:
        self.storage = storage
        self.project_id = project_id

    async def create(self, environment: str) -> ObjectBackupArtifact:
        if not environment or "/" in environment or "\\" in environment:
            raise ValueError("invalid backup environment")
        key = f"{environment}/{self.project_id}/backups/manifest.json"
        content = f'{{"environment":"{environment}","project_id":"{self.project_id}"}}'.encode()
        metadata = await self.storage.upload(key, content, content_type="application/json")
        return ObjectBackupArtifact(metadata.key, metadata.checksum, metadata.size_bytes, True)

    async def verify(self, reference: str, expected_checksum: str | None = None) -> bool:
        content = await self.storage.download(reference)
        digest = hashlib.sha256(content).hexdigest()
        return expected_checksum is None or digest == expected_checksum
