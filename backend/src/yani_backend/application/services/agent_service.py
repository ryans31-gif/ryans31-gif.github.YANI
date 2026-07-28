"""Application facade for specialist-agent definitions."""

from uuid import UUID

from yani_backend.application.agents.schemas import AgentDefinitionRecord
from yani_backend.application.orchestration.manager import OrchestrationManager


class AgentService:
    def __init__(self, manager: OrchestrationManager) -> None:
        self._manager = manager

    async def list(self) -> tuple[AgentDefinitionRecord, ...]:
        return await self._manager.list_agents()

    async def update(
        self, agent_id: UUID, *, enabled: bool | None = None, model_name: str | None = None
    ) -> AgentDefinitionRecord:
        return await self._manager.update_agent(agent_id, enabled=enabled, model_name=model_name)
