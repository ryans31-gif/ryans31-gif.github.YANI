"""Operational readiness orchestration."""

from dataclasses import dataclass

from yani_backend.application.ports.database import DatabaseHealthPort


@dataclass(frozen=True, slots=True)
class ReadinessService:
    """Check whether required infrastructure is reachable."""

    database: DatabaseHealthPort

    async def check(self) -> None:
        """Raise when a required dependency is unavailable."""
        await self.database.ping()
