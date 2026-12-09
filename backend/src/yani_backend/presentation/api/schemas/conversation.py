"""Conversation and chat HTTP contracts."""

from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from yani_backend.domain.value_objects import MessageRole, MessageStatus


class ConversationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID
    title: str = Field(min_length=1, max_length=240)


class ConversationResponse(BaseModel):
    id: UUID
    project_id: UUID
    created_by_id: UUID | None
    title: str
    status: str
    created_at: datetime
    updated_at: datetime


class ConversationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=240)


class MessageCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=100_000)


class MessageResponse(BaseModel):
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


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=100_000)
    conversation_id: UUID | None = None
    project_id: UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=240)

    @model_validator(mode="after")
    def require_conversation_or_project(self) -> Self:
        if self.conversation_id is None and self.project_id is None:
            raise ValueError("conversation_id or project_id is required")
        return self


class ChatResponse(BaseModel):
    conversation_id: UUID
    message_id: UUID
    content: str
    provider: str
    model: str
    intent: str
    status: MessageStatus
    created_at: datetime
    input_token_count: int | None = None
    output_token_count: int | None = None


class ModelResponse(BaseModel):
    provider: str
    model: str
    enabled: bool = True
    supports_streaming: bool
