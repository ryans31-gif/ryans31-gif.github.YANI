"""Database-backed API integration tests using the free mock provider."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import cast
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select

from yani_backend.application.ai import ModelGateway, PromptBuilder, ResponseParser
from yani_backend.application.ai.exceptions import ProviderTimeoutError
from yani_backend.application.ai.providers import (
    AIProvider,
    AIResponse,
    AIStreamChunk,
    GenerationRequest,
)
from yani_backend.application.orchestrator import (
    ENGINEERING_SYSTEM_PROMPT,
    ConversationOrchestrator,
    IntentClassifier,
)
from yani_backend.application.ports.security import AccessTokenServicePort
from yani_backend.application.security import AuthPrincipal
from yani_backend.application.services import ContextService, ConversationService, MessageService
from yani_backend.bootstrap import create_app
from yani_backend.domain.value_objects import MessageRole, MessageStatus
from yani_backend.infrastructure.config import Settings
from yani_backend.infrastructure.database import Base, Database
from yani_backend.infrastructure.database.models import Conversation, Message, Project, User


class TimeoutProvider(AIProvider):
    @property
    def name(self) -> str:
        return "timeout"

    @property
    def supports_streaming(self) -> bool:
        return True

    async def generate(self, request: GenerationRequest) -> AIResponse:
        del request
        raise ProviderTimeoutError

    def stream(self, request: GenerationRequest) -> AsyncIterator[AIStreamChunk]:
        del request
        return self._failed_stream()

    async def _failed_stream(self) -> AsyncIterator[AIStreamChunk]:
        raise ProviderTimeoutError
        yield  # pragma: no cover

    async def health_check(self) -> bool:
        return False

    async def list_models(self) -> tuple[str, ...]:
        return ("timeout-model",)


@dataclass(slots=True)
class EngineContext:
    app: FastAPI
    client: httpx.AsyncClient
    database: Database
    owner_id: UUID
    other_id: UUID
    project_id: UUID
    owner_headers: dict[str, str]
    other_headers: dict[str, str]


def _token(app: FastAPI, user_id: UUID) -> str:
    service = cast(AccessTokenServicePort, app.state.access_token_service)
    return service.issue_access_token(AuthPrincipal(subject=str(user_id)))


@pytest.fixture
async def engine_context() -> AsyncIterator[EngineContext]:
    database_url = "sqlite+aiosqlite:///:memory:"
    database = Database(database_url)
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    owner = User(id=uuid4(), email="owner@example.test", display_name="Owner")
    other = User(id=uuid4(), email="other@example.test", display_name="Other")
    project = Project(
        id=uuid4(),
        owner_id=owner.id,
        name="Yani Test Project",
        description="A safe integration project",
        requirements="Keep services modular",
        decisions="Use FastAPI and PostgreSQL",
        technology_stack=["Python", "FastAPI", "PostgreSQL"],
    )
    async with database.session() as session:
        session.add_all((owner, other, project))
        await session.commit()

    settings = Settings(
        app_env="test",
        database_url=database_url,
        docs_enabled=False,
        cors_origins=[],
        ai_provider="mock",
        ai_model="mock-engineer-v1",
    )
    app = create_app(settings=settings, database=database)
    owner_headers = {"Authorization": f"Bearer {_token(app, owner.id)}"}
    other_headers = {"Authorization": f"Bearer {_token(app, other.id)}"}
    transport = httpx.ASGITransport(app=app)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield EngineContext(
                app=app,
                client=client,
                database=database,
                owner_id=owner.id,
                other_id=other.id,
                project_id=project.id,
                owner_headers=owner_headers,
                other_headers=other_headers,
            )


async def _create_conversation(context: EngineContext) -> UUID:
    response = await context.client.post(
        "/api/v1/conversations",
        headers=context.owner_headers,
        json={"project_id": str(context.project_id), "title": "Database design"},
    )
    assert response.status_code == 201, response.text
    return UUID(response.json()["id"])


async def test_local_registration_login_and_session(engine_context: EngineContext) -> None:
    registration = await engine_context.client.post(
        "/api/v1/auth/register",
        json={
            "email": "workspace@example.test",
            "display_name": "Workspace Engineer",
            "password": "correct-horse-battery-staple",
        },
    )

    assert registration.status_code == 201, registration.text
    token = registration.json()["access_token"]
    session = await engine_context.client.get(
        "/api/v1/auth/session",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert session.status_code == 200
    assert session.json()["roles"] == ["member"]
    UUID(session.json()["subject"])

    login = await engine_context.client.post(
        "/api/v1/auth/token",
        data={
            "username": "workspace@example.test",
            "password": "correct-horse-battery-staple",
        },
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"


async def test_project_workspace_create_list_and_archive(engine_context: EngineContext) -> None:
    created = await engine_context.client.post(
        "/api/v1/projects",
        headers=engine_context.owner_headers,
        json={
            "name": "Professional web workspace",
            "description": "A focused engineering environment",
            "problem_statement": "Engineering decisions lack durable context",
            "intended_users": "Software teams",
            "requirements": "Keep controllers thin",
            "technology_stack": ["React", "FastAPI", "PostgreSQL"],
            "stage": "building",
            "learning_mode": True,
        },
    )
    assert created.status_code == 201, created.text
    project_id = created.json()["id"]
    assert created.json()["status"] == "active"
    assert created.json()["conversation_count"] == 0

    listing = await engine_context.client.get(
        "/api/v1/projects",
        headers=engine_context.owner_headers,
    )
    assert listing.status_code == 200
    assert project_id in {item["id"] for item in listing.json()}

    conversations = await engine_context.client.get(
        f"/api/v1/projects/{project_id}/conversations",
        headers=engine_context.owner_headers,
    )
    assert conversations.status_code == 200
    assert conversations.json() == []

    archived = await engine_context.client.patch(
        f"/api/v1/projects/{project_id}",
        headers=engine_context.owner_headers,
        json={"status": "archived"},
    )
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"


async def test_authenticated_conversation_creation_and_read(engine_context: EngineContext) -> None:
    conversation_id = await _create_conversation(engine_context)

    response = await engine_context.client.get(
        f"/api/v1/conversations/{conversation_id}",
        headers=engine_context.owner_headers,
    )

    assert response.status_code == 200
    assert response.json()["project_id"] == str(engine_context.project_id)
    async with engine_context.database.session() as session:
        assert await session.get(Conversation, conversation_id) is not None


async def test_chat_persists_user_and_assistant_messages(engine_context: EngineContext) -> None:
    conversation_id = await _create_conversation(engine_context)

    response = await engine_context.client.post(
        "/api/v1/chat",
        headers=engine_context.owner_headers,
        json={
            "conversation_id": str(conversation_id),
            "content": "Explain how a PostgreSQL index works",
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["conversation_id"] == str(conversation_id)
    assert body["provider"] == "mock"
    assert body["model"] == "mock-engineer-v1"
    assert body["intent"] == "database"
    assert body["status"] == "completed"
    assert body["input_token_count"] > 0
    async with engine_context.database.session() as session:
        records = tuple(
            (
                await session.scalars(
                    select(Message)
                    .where(Message.conversation_id == conversation_id)
                    .order_by(Message.created_at, Message.id)
                )
            ).all()
        )
    assert [record.role for record in records] == [MessageRole.USER, MessageRole.ASSISTANT]
    assert all(record.status == MessageStatus.COMPLETED for record in records)
    assert records[1].provider_name == "mock"

    messages_response = await engine_context.client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=engine_context.owner_headers,
    )
    assert messages_response.status_code == 200
    assert len(messages_response.json()) == 2


async def test_unauthorized_conversation_access_is_forbidden(engine_context: EngineContext) -> None:
    conversation_id = await _create_conversation(engine_context)

    response = await engine_context.client.get(
        f"/api/v1/conversations/{conversation_id}",
        headers=engine_context.other_headers,
    )

    assert response.status_code == 403
    assert response.json()["code"] == "conversation_access_denied"


async def test_mock_chat_stream_uses_structured_sse(engine_context: EngineContext) -> None:
    conversation_id = await _create_conversation(engine_context)

    response = await engine_context.client.post(
        "/api/v1/chat/stream",
        headers=engine_context.owner_headers,
        json={"conversation_id": str(conversation_id), "content": "Write code for a queue"},
    )

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "event: start\n" in response.text
    assert "event: token\n" in response.text
    assert "event: complete\n" in response.text
    assert '"status":"completed"' in response.text
    async with engine_context.database.session() as session:
        records = tuple(
            (
                await session.scalars(
                    select(Message).where(Message.conversation_id == conversation_id)
                )
            ).all()
        )
    assert len(records) == 2
    assert (
        next(record for record in records if record.role is MessageRole.ASSISTANT).status
        == MessageStatus.COMPLETED
    )


async def test_models_endpoint_lists_selected_mock_model(engine_context: EngineContext) -> None:
    response = await engine_context.client.get(
        "/api/v1/models",
        headers=engine_context.owner_headers,
    )

    assert response.status_code == 200
    assert response.json() == [
        {
            "provider": "mock",
            "model": "mock-engineer-v1",
            "enabled": True,
            "supports_streaming": True,
        }
    ]


async def test_provider_timeout_preserves_user_message_and_marks_failure(
    engine_context: EngineContext,
) -> None:
    conversation_id = await _create_conversation(engine_context)
    gateway = ModelGateway(
        providers={"timeout": TimeoutProvider()},
        provider_name="timeout",
        model="timeout-model",
        max_output_tokens=32,
        temperature=0,
    )
    engine_context.app.state.conversation_orchestrator = ConversationOrchestrator(
        conversations=cast(ConversationService, engine_context.app.state.conversation_service),
        messages=cast(MessageService, engine_context.app.state.message_service),
        context=cast(ContextService, engine_context.app.state.context_service),
        gateway=gateway,
        prompt_builder=PromptBuilder(
            system_prompt=ENGINEERING_SYSTEM_PROMPT,
            context_char_limit=10_000,
        ),
        response_parser=ResponseParser(),
        intent_classifier=IntentClassifier(),
        learning_mode=False,
    )

    response = await engine_context.client.post(
        "/api/v1/chat",
        headers=engine_context.owner_headers,
        json={"conversation_id": str(conversation_id), "content": "Explain a mutex"},
    )

    assert response.status_code == 504
    assert response.json()["code"] == "provider_timeout"
    assert "key" not in response.text.lower()
    async with engine_context.database.session() as session:
        records = tuple(
            (
                await session.scalars(
                    select(Message)
                    .where(Message.conversation_id == conversation_id)
                    .order_by(Message.created_at, Message.id)
                )
            ).all()
        )
    assert records[0].role == MessageRole.USER
    assert records[0].status == MessageStatus.COMPLETED
    assert records[1].role == MessageRole.ASSISTANT
    assert records[1].status == MessageStatus.FAILED
    assert records[1].error_message == "provider_timeout"
