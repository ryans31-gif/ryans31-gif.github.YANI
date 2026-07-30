"""S3-compatible adapter boundary.

The optional SDK is intentionally not a backend dependency. Deployments can
provide an adapter at composition time without exposing credentials to API
handlers.
"""

from collections.abc import Awaitable, Callable

from yani_backend.application.storage.base import ObjectMetadata


class S3CompatibleStorage:
    def __init__(
        self,
        *,
        uploader: Callable[[str, bytes, str], Awaitable[ObjectMetadata]],
        downloader: Callable[[str], Awaitable[bytes]],
        deleter: Callable[[str], Awaitable[None]],
        checker: Callable[[], Awaitable[bool]],
    ) -> None:
        self._uploader = uploader
        self._downloader = downloader
        self._deleter = deleter
        self._checker = checker

    async def upload(
        self, key: str, content: bytes, *, content_type: str = "application/octet-stream"
    ) -> ObjectMetadata:
        return await self._uploader(key, content, content_type)

    async def download(self, key: str) -> bytes:
        return await self._downloader(key)

    async def delete(self, key: str) -> None:
        await self._deleter(key)

    async def health_check(self) -> dict[str, str]:
        return {"status": "ready" if await self._checker() else "unavailable", "provider": "s3"}
