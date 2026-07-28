"""Durable conversation message service."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from yani_backend.application.ai.providers import TokenUsage
from yani_backend.domain.value_objects import MessageRole, MessageStatus


@dataclass(frozen=True, slots=True)
class MessageRecord:
    id: UUID
    conversation_id: UUID
    role: MessageRole
    content: str
    status: MessageStatus
    model_name: str | None
    provider_name: str | None
    input_token_count: int | None
    output_token_count: int | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class MessageRepositoryPort(Protocol):
    async def create_message(
        self,
        *,
        conversation_id: UUID,
        role: MessageRole,
        content: str,
        status: MessageStatus,
        model_name: str | None = None,
        provider_name: str | None = None,
    ) -> MessageRecord: ...
    async def list_messages(
        self, conversation_id: UUID, limit: int
    ) -> tuple[MessageRecord, ...]: ...
    async def list_completed_messages(
        self, conversation_id: UUID, limit: int
    ) -> tuple[MessageRecord, ...]: ...
    async def complete_message(
        self, message_id: UUID, content: str, usage: TokenUsage
    ) -> MessageRecord: ...
    async def fail_message(self, message_id: UUID, error_code: str) -> MessageRecord: ...
    async def cancel_message(self, message_id: UUID) -> MessageRecord: ...


class MessageService:
    def __init__(self, repository: MessageRepositoryPort, *, history_limit: int) -> None:
        self._repository = repository
        self._history_limit = history_limit

    async def save_user(self, conversation_id: UUID, content: str) -> MessageRecord:
        return await self._repository.create_message(
            conversation_id=conversation_id,
            role=MessageRole.USER,
            content=content.strip(),
            status=MessageStatus.COMPLETED,
        )

    async def start_assistant(
        self, conversation_id: UUID, provider: str, model: str
    ) -> MessageRecord:
        return await self._repository.create_message(
            conversation_id=conversation_id,
            role=MessageRole.ASSISTANT,
            content="Response pending",
            status=MessageStatus.PENDING,
            model_name=model,
            provider_name=provider,
        )

    async def history(self, conversation_id: UUID) -> tuple[MessageRecord, ...]:
        return await self._repository.list_completed_messages(
            conversation_id,
            self._history_limit,
        )

    async def list(self, conversation_id: UUID) -> tuple[MessageRecord, ...]:
        return await self._repository.list_messages(conversation_id, self._history_limit)

    async def complete(self, message_id: UUID, content: str, usage: TokenUsage) -> MessageRecord:
        return await self._repository.complete_message(message_id, content, usage)

    async def fail(self, message_id: UUID, error_code: str) -> MessageRecord:
        return await self._repository.fail_message(message_id, error_code)

    async def cancel(self, message_id: UUID) -> MessageRecord:
        return await self._repository.cancel_message(message_id)
