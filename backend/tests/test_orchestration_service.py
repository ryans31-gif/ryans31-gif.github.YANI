"""SQLite orchestration integration coverage."""

import asyncio
import json
from collections.abc import AsyncIterator
from uuid import uuid4

import pytest

from yani_backend.application.agents.schemas import OrchestrationMode, OrchestrationStatus
from yani_backend.application.ai.gateway import ModelGateway
from yani_backend.application.ai.providers import (
    AIProvider,
    AIResponse,
    AIStreamChunk,
    GenerationRequest,
)
from yani_backend.application.ai.providers.base import TokenUsage
from yani_backend.application.orchestration.manager import OrchestrationManager
from yani_backend.infrastructure.database import Base, Database
from yani_backend.infrastructure.database.models import Project, User
from yani_backend.infrastructure.database.repositories.orchestration import (
    SQLAlchemyOrchestrationRepository,
)


class ConfiguredSpecialistProvider(AIProvider):
    """Small provider double proving specialists use the gateway boundary."""

    @property
    def name(self) -> str:
        return "configured-test"

    @property
    def supports_streaming(self) -> bool:
        return False

    async def generate(self, request: GenerationRequest) -> AIResponse:
        system_prompt = request.messages[0].content
        if "Decompose an engineering request" in system_prompt:
            content = json.dumps(
                {
                    "tasks": [
                        {
                            "title": "Provider architecture",
                            "description": "Define the implementation boundary.",
                            "required_capabilities": ["architecture_design"],
                            "assigned_agent_role": "software_architect",
                            "expected_output": "Architecture recommendation.",
                        },
                        {
                            "title": "Provider verification",
                            "description": "Define verification evidence.",
                            "required_capabilities": ["testing"],
                            "assigned_agent_role": "test_engineer",
                            "expected_output": "Test plan.",
                            "dependency_indices": [0],
                        },
                    ]
                }
            )
        elif "Review a specialist result" in system_prompt:
            content = json.dumps(
                {
                    "outcome": "approved_with_notes",
                    "comments": "Provider-backed review completed.",
                    "requested_changes": [],
                }
            )
        else:
            content = json.dumps(
                {
                    "agent_role": "backend_engineer",
                    "summary": "Provider-backed specialist result.",
                    "findings": [request.model],
                    "required_tests": ["run unit tests"],
                    "model_name": f"configured-{request.model}",
                }
            )
        return AIResponse(content, self.name, request.model, TokenUsage(4, 8))

    async def stream(self, request: GenerationRequest) -> AsyncIterator[AIStreamChunk]:
        yield AIStreamChunk("unused", self.name, request.model)

    async def health_check(self) -> bool:
        return True

    async def list_models(self) -> tuple[str, ...]:
        return ("architect-model", "backend-model", "test-model")


@pytest.mark.asyncio
async def test_mock_orchestration_runs_bounded_tasks_and_records_events() -> None:
    database = Database("sqlite+aiosqlite:///:memory:")
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    user_id, project_id = uuid4(), uuid4()
    async with database.session() as session:
        session.add(User(id=user_id, email="orchestration@example.test", display_name="Agent user"))
        session.add(Project(id=project_id, owner_id=user_id, name="Agent project"))
        await session.commit()
    manager = OrchestrationManager(repository=SQLAlchemyOrchestrationRepository(database))
    await manager.initialize()
    run = await manager.create(
        user_id=user_id,
        project_id=project_id,
        conversation_id=None,
        title="Backend sample",
        objective="Build a backend API and tests",
        mode=OrchestrationMode.PROPOSAL,
    )
    await manager.start(run.id, user_id)
    for _ in range(300):
        current = await manager.get(run.id, user_id)
        if current.status in {
            OrchestrationStatus.COMPLETED,
            OrchestrationStatus.FAILED,
            OrchestrationStatus.WAITING_FOR_USER,
        }:
            break
        await asyncio.sleep(0.02)
    tasks = await manager.tasks(run.id, user_id)
    events = await manager.events(run.id, user_id)
    assert current.status is OrchestrationStatus.COMPLETED
    assert tasks and all(item.spec.status.value == "completed" for item in tasks)
    assert [event.sequence for event in events] == list(range(1, len(events) + 1))
    await manager.shutdown()
    reloaded = OrchestrationManager(repository=SQLAlchemyOrchestrationRepository(database))
    await reloaded.initialize()
    assert len(await reloaded.events(run.id, user_id)) == len(events)
    assert await reloaded.results(run.id, user_id)
    assert await reloaded.unified_result(run.id, user_id)
    await reloaded.shutdown()
    await database.dispose()


@pytest.mark.asyncio
async def test_configured_provider_runs_specialists_and_reviews_through_gateway() -> None:
    database = Database("sqlite+aiosqlite:///:memory:")
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    user_id, project_id = uuid4(), uuid4()
    async with database.session() as session:
        session.add(User(id=user_id, email="provider@example.test", display_name="Provider user"))
        session.add(Project(id=project_id, owner_id=user_id, name="Provider project"))
        await session.commit()
    gateway = ModelGateway(
        providers={"configured-test": ConfiguredSpecialistProvider()},
        provider_name="configured-test",
        model="backend-model",
        max_output_tokens=1024,
        temperature=0,
    )
    manager = OrchestrationManager(
        repository=SQLAlchemyOrchestrationRepository(database), gateway=gateway
    )
    await manager.initialize()
    run = await manager.create(
        user_id=user_id,
        project_id=project_id,
        conversation_id=None,
        title="Provider-backed sample",
        objective="Build a backend API and tests",
        mode=OrchestrationMode.PROPOSAL,
    )
    await manager.start(run.id, user_id)
    # Provider-backed review includes several persisted review events and can
    # exceed two seconds on a busy CI worker; keep the test bounded but stable.
    for _ in range(300):
        current = await manager.get(run.id, user_id)
        if current.status in {
            OrchestrationStatus.COMPLETED,
            OrchestrationStatus.FAILED,
            OrchestrationStatus.WAITING_FOR_USER,
        }:
            break
        await asyncio.sleep(0.02)
    assert current.status is OrchestrationStatus.COMPLETED
    results = await manager.results(run.id, user_id)
    assert results and all(item.output.model_name.startswith("configured-") for item in results)
    assert await manager.events(run.id, user_id)
    await manager.shutdown()
    await database.dispose()
