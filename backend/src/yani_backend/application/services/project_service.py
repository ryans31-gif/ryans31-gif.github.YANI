"""Project workspace use cases for authenticated clients."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from yani_backend.application.errors import ResourceNotFoundError
from yani_backend.application.services.conversation_service import ConversationRecord


@dataclass(frozen=True, slots=True)
class ProjectRecord:
    id: UUID
    owner_id: UUID
    name: str
    description: str | None
    problem_statement: str | None
    intended_users: str | None
    requirements: str | None
    decisions: str | None
    risks: str | None
    technology_stack: tuple[str, ...]
    stage: str
    status: str
    learning_mode: bool
    conversation_count: int
    recent_conversation_id: UUID | None
    recent_conversation_title: str | None
    created_at: datetime
    updated_at: datetime


class ProjectRepositoryPort(Protocol):
    async def list_for_user(self, user_id: UUID) -> tuple[ProjectRecord, ...]: ...
    async def get_for_user(self, project_id: UUID, user_id: UUID) -> ProjectRecord | None: ...
    async def create_project(
        self,
        *,
        user_id: UUID,
        name: str,
        description: str | None,
        problem_statement: str | None,
        intended_users: str | None,
        requirements: str | None,
        technology_stack: tuple[str, ...],
        stage: str,
        learning_mode: bool,
    ) -> ProjectRecord: ...
    async def archive_project(self, project_id: UUID, user_id: UUID) -> ProjectRecord | None: ...
    async def list_conversations(
        self, project_id: UUID, user_id: UUID
    ) -> tuple[ConversationRecord, ...] | None: ...
    async def rename_conversation(
        self, conversation_id: UUID, user_id: UUID, title: str
    ) -> ConversationRecord | None: ...


class ProjectService:
    def __init__(self, repository: ProjectRepositoryPort) -> None:
        self._repository = repository

    async def list(self, user_id: UUID) -> tuple[ProjectRecord, ...]:
        return await self._repository.list_for_user(user_id)

    async def get(self, project_id: UUID, user_id: UUID) -> ProjectRecord:
        project = await self._repository.get_for_user(project_id, user_id)
        if project is None:
            raise ResourceNotFoundError("Project", str(project_id))
        return project

    async def create(
        self,
        *,
        user_id: UUID,
        name: str,
        description: str | None,
        problem_statement: str | None,
        intended_users: str | None,
        requirements: str | None,
        technology_stack: tuple[str, ...],
        stage: str,
        learning_mode: bool,
    ) -> ProjectRecord:
        return await self._repository.create_project(
            user_id=user_id,
            name=name.strip(),
            description=description,
            problem_statement=problem_statement,
            intended_users=intended_users,
            requirements=requirements,
            technology_stack=technology_stack,
            stage=stage,
            learning_mode=learning_mode,
        )

    async def archive(self, project_id: UUID, user_id: UUID) -> ProjectRecord:
        project = await self._repository.archive_project(project_id, user_id)
        if project is None:
            raise ResourceNotFoundError("Project", str(project_id))
        return project

    async def conversations(
        self, project_id: UUID, user_id: UUID
    ) -> tuple[ConversationRecord, ...]:
        conversations = await self._repository.list_conversations(project_id, user_id)
        if conversations is None:
            raise ResourceNotFoundError("Project", str(project_id))
        return conversations

    async def rename_conversation(
        self, conversation_id: UUID, user_id: UUID, title: str
    ) -> ConversationRecord:
        conversation = await self._repository.rename_conversation(
            conversation_id, user_id, title.strip()
        )
        if conversation is None:
            raise ResourceNotFoundError("Conversation", str(conversation_id))
        return conversation
