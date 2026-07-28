"""Task lifecycle facade for orchestration clients."""

from uuid import UUID

from yani_backend.application.orchestration.manager import OrchestrationManager
from yani_backend.application.orchestration.schemas import TaskRecord


class AgentTaskService:
    def __init__(self, manager: OrchestrationManager) -> None:
        self._manager = manager

    async def retry(self, task_id: UUID, user_id: UUID) -> TaskRecord:
        return await self._manager.retry_task(task_id, user_id)

    async def reassign(self, task_id: UUID, user_id: UUID, agent_id: UUID) -> TaskRecord:
        return await self._manager.reassign_task(task_id, user_id, agent_id)
