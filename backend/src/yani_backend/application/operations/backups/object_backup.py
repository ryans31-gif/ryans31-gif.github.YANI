"""Object-storage backup adapter boundary."""

from typing import Protocol


class ObjectBackup(Protocol):
    async def create(self, environment: str) -> str: ...

    async def verify(self, reference: str) -> bool: ...
