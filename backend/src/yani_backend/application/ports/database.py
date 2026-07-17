"""Application-owned contracts for database operational checks."""

from typing import Protocol


class DatabaseHealthPort(Protocol):
    """Contract needed by operational readiness checks."""

    async def ping(self) -> None:
        """Raise an exception when the database cannot accept queries."""
        ...


class DatabaseLifecyclePort(DatabaseHealthPort, Protocol):
    """Database contract used by the application composition root."""

    async def dispose(self) -> None:
        """Release database resources held by the adapter."""
        ...
