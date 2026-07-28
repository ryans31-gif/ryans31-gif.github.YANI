"""Conflict lifecycle facade."""

from uuid import UUID

from yani_backend.application.orchestration.manager import OrchestrationManager
from yani_backend.application.orchestration.schemas import ConflictRecord


class ConflictService:
    def __init__(self, manager: OrchestrationManager) -> None:
        self._manager = manager

    async def resolve(self, conflict_id: UUID, user_id: UUID, resolution: str) -> ConflictRecord:
        return await self._manager.resolve_conflict(conflict_id, user_id, resolution)
