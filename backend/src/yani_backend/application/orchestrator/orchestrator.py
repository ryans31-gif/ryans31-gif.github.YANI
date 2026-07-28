"""Application orchestration for durable provider-independent chat."""

import asyncio
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from uuid import UUID

from yani_backend.application.ai.exceptions import AIError, StreamingFailureError
from yani_backend.application.ai.gateway import ModelGateway
from yani_backend.application.ai.prompt_builder import PromptBuilder
from yani_backend.application.ai.providers import ProviderMessage, TokenUsage
from yani_backend.application.ai.response_parser import ResponseParser
from yani_backend.application.errors import ApplicationError
from yani_backend.application.memory.retrieval import MemoryRetrievalPort
from yani_backend.application.memory.schemas import RetrievalResult
from yani_backend.application.orchestrator.intent_classifier import Intent, IntentClassifierPort
from yani_backend.application.services.context_service import ContextService
from yani_backend.application.services.conversation_service import (
    ConversationRecord,
    ConversationService,
)
from yani_backend.application.services.message_service import MessageRecord, MessageService

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PreparedChat:
    conversation: ConversationRecord
    user_id: UUID
    user_message: MessageRecord
    assistant_message: MessageRecord
    intent: Intent
    prompt: tuple[ProviderMessage, ...]
    memory_result: RetrievalResult | None = None


@dataclass(frozen=True, slots=True)
class ChatResult:
    conversation: ConversationRecord
    user_message: MessageRecord
    assistant_message: MessageRecord
    intent: Intent
    provider: str
    model: str
    usage: TokenUsage


@dataclass(frozen=True, slots=True)
class ChatStreamChunk:
    delta: str
    provider: str
    model: str
    intent: Intent
    assistant_message: MessageRecord | None = None
    usage: TokenUsage | None = None
    done: bool = False


class ConversationOrchestrator:
    """Coordinate authorization, safe context, model I/O, and durable messages."""

    def __init__(
        self,
        *,
        conversations: ConversationService,
        messages: MessageService,
        context: ContextService,
        gateway: ModelGateway,
        prompt_builder: PromptBuilder,
        response_parser: ResponseParser,
        intent_classifier: IntentClassifierPort,
        learning_mode: bool,
        memory: MemoryRetrievalPort | None = None,
    ) -> None:
        self._conversations = conversations
        self._messages = messages
        self._context = context
        self._gateway = gateway
        self._prompt_builder = prompt_builder
        self._response_parser = response_parser
        self._intent_classifier = intent_classifier
        self._learning_mode = learning_mode
        self._memory = memory

    @property
    def gateway(self) -> ModelGateway:
        return self._gateway

    async def prepare(self, *, conversation_id: UUID, user_id: UUID, content: str) -> PreparedChat:
        """Persist the user input and construct a safe, bounded model request."""
        conversation = await self._conversations.get_accessible(conversation_id, user_id)
        project = await self._context.get_project(conversation.project_id, user_id)
        user_message = await self._messages.save_user(conversation_id, content)
        intent = self._intent_classifier.classify(content)
        history = await self._messages.history(conversation_id)
        memory_result = None
        if self._memory is not None:
            try:
                memory_result = await self._memory.retrieve(
                    user_id=user_id,
                    project_id=conversation.project_id,
                    query=content,
                    conversation_id=conversation_id,
                )
            except Exception as exc:
                logger.warning("memory_retrieval_unavailable error=%s", type(exc).__name__)
        assistant_message = await self._messages.start_assistant(
            conversation_id,
            self._gateway.provider_name,
            self._gateway.model,
        )
        try:
            prompt = self._prompt_builder.build(
                project=project,
                history=tuple(
                    ProviderMessage(role=record.role, content=record.content) for record in history
                ),
                intent=intent.value,
                learning_mode=self._learning_mode,
                memory_context=self._memory_context(memory_result),
            )
        except asyncio.CancelledError:
            await self._messages.cancel(assistant_message.id)
            raise
        except Exception as exc:
            await self._messages.fail(assistant_message.id, self._error_code(exc))
            raise
        return PreparedChat(
            conversation=conversation,
            user_id=user_id,
            user_message=user_message,
            assistant_message=assistant_message,
            intent=intent,
            prompt=prompt,
            memory_result=memory_result,
        )

    async def chat(self, *, conversation_id: UUID, user_id: UUID, content: str) -> ChatResult:
        prepared = await self.prepare(
            conversation_id=conversation_id,
            user_id=user_id,
            content=content,
        )
        try:
            response = await self._gateway.generate(prepared.prompt)
            content = self._response_parser.parse(response.content)
            assistant = await self._messages.complete(
                prepared.assistant_message.id,
                content,
                response.usage,
            )
            await self._record_memory_usage(prepared, assistant.id)
        except asyncio.CancelledError:
            await self._messages.cancel(prepared.assistant_message.id)
            raise
        except Exception as exc:
            await self._messages.fail(prepared.assistant_message.id, self._error_code(exc))
            logger.warning(
                "AI generation failed",
                extra={
                    "conversation_id": str(conversation_id),
                    "error_code": self._error_code(exc),
                },
            )
            raise
        return ChatResult(
            conversation=prepared.conversation,
            user_message=prepared.user_message,
            assistant_message=assistant,
            intent=prepared.intent,
            provider=response.provider,
            model=response.model,
            usage=response.usage,
        )

    async def stream_prepared(self, prepared: PreparedChat) -> AsyncIterator[ChatStreamChunk]:
        """Stream a prepared request and persist exactly one final assistant message."""
        parts: list[str] = []
        usage = TokenUsage()
        provider = self._gateway.provider_name
        model = self._gateway.model
        try:
            async for chunk in self._gateway.stream(prepared.prompt):
                provider = chunk.provider
                model = chunk.model
                if chunk.usage is not None:
                    usage = chunk.usage
                if chunk.content:
                    parts.append(chunk.content)
                    yield ChatStreamChunk(
                        delta=chunk.content,
                        provider=provider,
                        model=model,
                        intent=prepared.intent,
                    )
            content = self._response_parser.parse("".join(parts))
            assistant = await self._messages.complete(prepared.assistant_message.id, content, usage)
            await self._record_memory_usage(prepared, assistant.id)
            yield ChatStreamChunk(
                delta="",
                provider=provider,
                model=model,
                intent=prepared.intent,
                assistant_message=assistant,
                usage=usage,
                done=True,
            )
        except asyncio.CancelledError:
            await self._messages.cancel(prepared.assistant_message.id)
            raise
        except Exception as exc:
            await self._messages.fail(prepared.assistant_message.id, self._error_code(exc))
            logger.warning(
                "AI streaming failed",
                extra={
                    "conversation_id": str(prepared.conversation.id),
                    "error_code": self._error_code(exc),
                },
            )
            if isinstance(exc, (AIError, ApplicationError)):
                raise
            raise StreamingFailureError from exc

    async def _record_memory_usage(
        self, prepared: PreparedChat, assistant_message_id: UUID
    ) -> None:
        if self._memory is None or prepared.memory_result is None:
            return
        try:
            await self._memory.record_usage(
                user_id=prepared.user_id,
                conversation_id=prepared.conversation.id,
                assistant_message_id=assistant_message_id,
                result=prepared.memory_result,
            )
        except Exception as exc:  # telemetry must not turn a completed answer into a failure
            logger.warning("memory_usage_record_failed error=%s", type(exc).__name__)

    @staticmethod
    def _error_code(exc: Exception) -> str:
        return exc.code if isinstance(exc, ApplicationError) else "generation_failed"

    @staticmethod
    def _memory_context(result: RetrievalResult | None) -> str | None:
        if result is None or not (result.memories or result.chunks):
            return None
        lines = [
            "Authorized retrieved memory (cite only listed sources; "
            "distinguish stale or inferred information):"
        ]
        for memory in result.memories:
            lines.append(
                f"- [{memory.memory_type.value}; status={memory.status.value}; id={memory.id}] "
                f"{memory.title}: {memory.content}"
            )
        for chunk in result.chunks:
            lines.append(
                f"- [knowledge; chunk={chunk.id}; checksum={chunk.checksum}] {chunk.content}"
            )
        return "\n".join(lines)
