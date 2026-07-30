import hashlib
from pathlib import Path

from yani_backend.application.storage.base import ObjectMetadata


class LocalObjectStorage:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        candidate = (self.root / key).resolve()
        if candidate == self.root or self.root not in candidate.parents:
            raise ValueError("storage key escapes the storage root")
        return candidate

    async def upload(
        self, key: str, content: bytes, *, content_type: str = "application/octet-stream"
    ) -> ObjectMetadata:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return ObjectMetadata(key, hashlib.sha256(content).hexdigest(), len(content), content_type)

    async def download(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    async def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    async def health_check(self) -> dict[str, str]:
        return {"status": "ready", "provider": "local"}
