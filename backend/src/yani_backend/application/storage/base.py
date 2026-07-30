from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ObjectMetadata:
    key: str
    checksum: str
    size_bytes: int
    content_type: str


class ObjectStorage(Protocol):
    async def upload(
        self, key: str, content: bytes, *, content_type: str = "application/octet-stream"
    ) -> ObjectMetadata: ...

    async def download(self, key: str) -> bytes: ...

    async def delete(self, key: str) -> None: ...

    async def health_check(self) -> dict[str, str]: ...
