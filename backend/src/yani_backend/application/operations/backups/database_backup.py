"""Database backup adapter boundary."""

from typing import Protocol


class DatabaseBackup(Protocol):
    async def create(self, environment: str) -> str: ...

    async def restore_test(self, reference: str) -> bool: ...
