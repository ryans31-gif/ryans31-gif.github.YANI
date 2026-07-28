"""Safe project context access."""

from typing import Protocol
from uuid import UUID

from yani_backend.application.ai.exceptions import UnauthorizedConversationAccessError
from yani_backend.application.ai.prompt_builder import ProjectContext


class ContextRepositoryPort(Protocol):
    async def get_accessible_project(
        self, project_id: UUID, user_id: UUID
    ) -> ProjectContext | None: ...


class ContextService:
    def __init__(self, repository: ContextRepositoryPort) -> None:
        self._repository = repository

    async def get_project(self, project_id: UUID, user_id: UUID) -> ProjectContext:
        project = await self._repository.get_accessible_project(project_id, user_id)
        if project is None:
            raise UnauthorizedConversationAccessError
        return project
