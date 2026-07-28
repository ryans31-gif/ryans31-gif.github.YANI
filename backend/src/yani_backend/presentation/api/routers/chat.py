"""Unified non-streaming and SSE chat endpoints."""

import json
from collections.abc import AsyncIterator
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from yani_backend.application.ai.exceptions import AIError
from yani_backend.application.orchestrator import ConversationOrchestrator
from yani_backend.application.services import ContextService, ConversationService
from yani_backend.presentation.api.dependencies import (
    get_context_service,
    get_conversation_orchestrator,
    get_conversation_service,
    get_current_user_id,
)
from yani_backend.presentation.api.schemas.conversation import (
    ChatRequest,
    ChatResponse,
    ModelResponse,
)

router = APIRouter(tags=["chat"])


def format_sse(event: str, data: dict[str, Any]) -> str:
    """Format one JSON Server-Sent Event without multiline ambiguity."""
    return f"event: {event}\ndata: {json.dumps(data, separators=(',', ':'), default=str)}\n\n"


async def _resolve_conversation(
    *,
    payload: ChatRequest,
    user_id: UUID,
    context: ContextService,
    conversations: ConversationService,
) -> UUID:
    if payload.conversation_id is not None:
        return payload.conversation_id
    assert payload.project_id is not None
    await context.get_project(payload.project_id, user_id)
    title = payload.title or payload.content.strip()[:80]
    conversation = await conversations.create(payload.project_id, user_id, title)
    return conversation.id


@router.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    context: Annotated[ContextService, Depends(get_context_service)],
    conversations: Annotated[ConversationService, Depends(get_conversation_service)],
    orchestrator: Annotated[ConversationOrchestrator, Depends(get_conversation_orchestrator)],
) -> ChatResponse:
    conversation_id = await _resolve_conversation(
        payload=payload,
        user_id=user_id,
        context=context,
        conversations=conversations,
    )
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


@router.post("/chat/stream", response_class=StreamingResponse)
async def stream_chat(
    payload: ChatRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    context: Annotated[ContextService, Depends(get_context_service)],
    conversations: Annotated[ConversationService, Depends(get_conversation_service)],
    orchestrator: Annotated[ConversationOrchestrator, Depends(get_conversation_orchestrator)],
) -> StreamingResponse:
    conversation_id = await _resolve_conversation(
        payload=payload,
        user_id=user_id,
        context=context,
        conversations=conversations,
    )
    prepared = await orchestrator.prepare(
        conversation_id=conversation_id,
        user_id=user_id,
        content=payload.content,
    )

    async def events() -> AsyncIterator[str]:
        yield format_sse(
            "start",
            {
                "conversation_id": conversation_id,
                "message_id": prepared.assistant_message.id,
                "provider": orchestrator.gateway.provider_name,
                "model": orchestrator.gateway.model,
                "intent": prepared.intent.value,
                "status": "pending",
                "created_at": prepared.assistant_message.created_at,
            },
        )
        try:
            async for chunk in orchestrator.stream_prepared(prepared):
                if not chunk.done:
                    yield format_sse("token", {"delta": chunk.delta})
                    continue
                assert chunk.assistant_message is not None
                yield format_sse(
                    "complete",
                    {
                        "conversation_id": conversation_id,
                        "message_id": chunk.assistant_message.id,
                        "provider": chunk.provider,
                        "model": chunk.model,
                        "intent": chunk.intent.value,
                        "status": chunk.assistant_message.status.value,
                        "created_at": chunk.assistant_message.created_at,
                        "input_token_count": chunk.usage.input_tokens if chunk.usage else None,
                        "output_token_count": chunk.usage.output_tokens if chunk.usage else None,
                    },
                )
        except AIError as exc:
            yield format_sse("error", {"code": exc.code, "detail": "AI response stream failed"})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/models", response_model=list[ModelResponse])
async def list_models(
    _: Annotated[UUID, Depends(get_current_user_id)],
    orchestrator: Annotated[ConversationOrchestrator, Depends(get_conversation_orchestrator)],
) -> list[ModelResponse]:
    models = await orchestrator.gateway.list_models()
    return [
        ModelResponse(
            provider=orchestrator.gateway.provider_name,
            model=model,
            supports_streaming=orchestrator.gateway.supports_streaming,
        )
        for model in models
    ]
