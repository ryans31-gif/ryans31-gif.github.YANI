"""SQLite integration coverage for memory boundaries and knowledge lifecycle."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import cast
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import FastAPI

from yani_backend.application.ports.security import AccessTokenServicePort
from yani_backend.application.security import AuthPrincipal
from yani_backend.bootstrap import create_app
from yani_backend.infrastructure.config import Settings
from yani_backend.infrastructure.database import Base, Database
from yani_backend.infrastructure.database.models import Project, User


@dataclass(slots=True)
class MemoryContext:
    app: FastAPI
    client: httpx.AsyncClient
    owner_headers: dict[str, str]
    other_headers: dict[str, str]
    project_id: UUID


def _headers(app: FastAPI, user_id: UUID) -> dict[str, str]:
    token_service = cast(AccessTokenServicePort, app.state.access_token_service)
    return {
        "Authorization": (
            "Bearer "
            f"{token_service.issue_access_token(AuthPrincipal(subject=str(user_id)))}"
        )
    }


@pytest.fixture
async def memory_context() -> AsyncIterator[MemoryContext]:
    database = Database("sqlite+aiosqlite:///:memory:")
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    owner, other = (
        User(id=uuid4(), email="memory-owner@example.test", display_name="Owner"),
        User(id=uuid4(), email="memory-other@example.test", display_name="Other"),
    )
    project = Project(id=uuid4(), owner_id=owner.id, name="Memory project", description="test")
    async with database.session() as session:
        session.add_all((owner, other, project))
        await session.commit()
    app = create_app(
        settings=Settings(
            app_env="test",
            database_url="sqlite+aiosqlite:///:memory:",
            cors_origins=[],
            docs_enabled=False,
        ),
        database=database,
    )
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield MemoryContext(
                app, client, _headers(app, owner.id), _headers(app, other.id), project.id
            )


@pytest.mark.asyncio
async def test_memory_and_document_lifecycle_is_project_and_user_scoped(
    memory_context: MemoryContext,
) -> None:
    created = await memory_context.client.post(
        "/api/v1/memory",
        headers=memory_context.owner_headers,
        json={
            "project_id": str(memory_context.project_id),
            "title": "Database choice",
            "content": "Use PostgreSQL",
            "memory_type": "technology_choice",
            "explicit_remember": True,
        },
    )
    assert created.status_code == 201, created.text
    memory_id = created.json()["id"]
    other = await memory_context.client.get(
        f"/api/v1/memory/{memory_id}", headers=memory_context.other_headers
    )
    assert other.status_code == 404
    document = await memory_context.client.post(
        "/api/v1/knowledge/documents",
        headers=memory_context.owner_headers,
        json={
            "project_id": str(memory_context.project_id),
            "relative_path": "docs/decision.md",
            "media_type": "text/markdown",
            "content": "# Database\nUse PostgreSQL and pgvector",
        },
    )
    assert document.status_code == 201, document.text
    document_id = document.json()["id"]
    search = await memory_context.client.post(
        "/api/v1/memory/search",
        headers=memory_context.owner_headers,
        json={"project_id": str(memory_context.project_id), "query": "PostgreSQL"},
    )
    assert search.status_code == 200, search.text
    assert search.json()["memories"]
    assert all("embedding" not in chunk for chunk in search.json()["chunks"])
    deleted = await memory_context.client.delete(
        f"/api/v1/memory/{memory_id}", headers=memory_context.owner_headers
    )
    assert deleted.status_code == 204
    deleted_document = await memory_context.client.delete(
        f"/api/v1/knowledge/documents/{document_id}", headers=memory_context.owner_headers
    )
    assert deleted_document.status_code == 204
    after = await memory_context.client.post(
        "/api/v1/memory/search",
        headers=memory_context.owner_headers,
        json={"project_id": str(memory_context.project_id), "query": "PostgreSQL"},
    )
    assert after.status_code == 200
    assert after.json()["memories"] == []
