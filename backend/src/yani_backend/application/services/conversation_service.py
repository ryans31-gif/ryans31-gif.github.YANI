"""Conversation lifecycle and authorization service."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from yani_backend.application.ai.exceptions import (
    ConversationNotFoundError,
    UnauthorizedConversationAccessError,
)


@dataclass(frozen=True, slots=True)
class ConversationRecord:
    id: UUID
    project_id: UUID
    created_by_id: UUID | None
    title: str
    status: str
    created_at: datetime
    updated_at: datetime


class ConversationRepositoryPort(Protocol):
    async def create(self, project_id: UUID, user_id: UUID, title: str) -> ConversationRecord: ...
    async def get(self, conversation_id: UUID) -> ConversationRecord | None: ...
    async def can_access(self, conversation_id: UUID, user_id: UUID) -> bool: ...


class ConversationService:
    def __init__(self, repository: ConversationRepositoryPort) -> None:
        self._repository = repository

    async def create(self, project_id: UUID, user_id: UUID, title: str) -> ConversationRecord:
        return await self._repository.create(project_id, user_id, title.strip())

    async def get_accessible(self, conversation_id: UUID, user_id: UUID) -> ConversationRecord:
        conversation = await self._repository.get(conversation_id)
        if conversation is None:
            raise ConversationNotFoundError
        if not await self._repository.can_access(conversation_id, user_id):
            raise UnauthorizedConversationAccessError
        return conversation
