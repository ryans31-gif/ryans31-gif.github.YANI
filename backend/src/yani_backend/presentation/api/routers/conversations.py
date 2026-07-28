"""Authenticated conversation lifecycle endpoints."""

from dataclasses import asdict
from typing import Annotated, Never
from uuid import UUID

from fastapi import APIRouter, Depends, status

from yani_backend.application.errors import FeatureUnavailableError
from yani_backend.application.orchestrator import ConversationOrchestrator
from yani_backend.application.services import (
    ContextService,
    ConversationService,
    MessageService,
    ProjectService,
)
from yani_backend.presentation.api.dependencies import (
    get_context_service,
    get_conversation_orchestrator,
    get_conversation_service,
    get_current_user_id,
    get_message_service,
    get_project_service,
)
from yani_backend.presentation.api.schemas.conversation import (
    ChatResponse,
    ConversationCreate,
    ConversationResponse,
    ConversationUpdate,
    MessageCreate,
    MessageResponse,
)

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("", response_model=None)
async def list_conversations() -> Never:
    """Preserve the Milestone 2 list placeholder until pagination is specified."""
    raise FeatureUnavailableError("conversations.list")


@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
async def create_conversation(
    payload: ConversationCreate,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    context: Annotated[ContextService, Depends(get_context_service)],
    conversations: Annotated[ConversationService, Depends(get_conversation_service)],
) -> ConversationResponse:
    await context.get_project(payload.project_id, user_id)
    record = await conversations.create(payload.project_id, user_id, payload.title)
    return ConversationResponse(**asdict(record))


@router.get("/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    conversations: Annotated[ConversationService, Depends(get_conversation_service)],
) -> ConversationResponse:
    record = await conversations.get_accessible(conversation_id, user_id)
    return ConversationResponse(**asdict(record))


@router.patch("/{conversation_id}", response_model=ConversationResponse)
async def rename_conversation(
    conversation_id: UUID,
    payload: ConversationUpdate,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
) -> ConversationResponse:
    record = await projects.rename_conversation(conversation_id, user_id, payload.title)
    return ConversationResponse(**asdict(record))


@router.get("/{conversation_id}/messages", response_model=list[MessageResponse])
async def list_messages(
    conversation_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    conversations: Annotated[ConversationService, Depends(get_conversation_service)],
    messages: Annotated[MessageService, Depends(get_message_service)],
) -> list[MessageResponse]:
    await conversations.get_accessible(conversation_id, user_id)
    return [MessageResponse(**asdict(record)) for record in await messages.list(conversation_id)]


@router.post("/{conversation_id}/messages", response_model=ChatResponse)
async def create_message(
    conversation_id: UUID,
    payload: MessageCreate,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    orchestrator: Annotated[ConversationOrchestrator, Depends(get_conversation_orchestrator)],
) -> ChatResponse:
    result = await orchestrator.chat(
        conversation_id=conversation_id,
        user_id=user_id,
        content=payload.content,
    )
    assistant = result.assistant_message
    return ChatResponse(
        conversation_id=conversation_id,
        message_id=assistant.id,
        content=assistant.content,
        provider=result.provider,
        model=result.model,
        intent=result.intent.value,
        status=assistant.status,
        created_at=assistant.created_at,
        input_token_count=result.usage.input_tokens,
        output_token_count=result.usage.output_tokens,
    )
