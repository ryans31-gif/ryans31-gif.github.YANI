"""Shared test fixtures."""

from collections.abc import AsyncIterator
from dataclasses import dataclass

import httpx
import pytest
from fastapi import FastAPI

from yani_backend.bootstrap import create_app
from yani_backend.infrastructure.config import Settings


@dataclass
class StubDatabase:
    """In-memory operational double; no database server is needed by unit tests."""

    healthy: bool = True
    disposed: bool = False

    async def ping(self) -> None:
        if not self.healthy:
            raise ConnectionError("database unavailable")

    async def dispose(self) -> None:
        self.disposed = True


@pytest.fixture
def stub_database() -> StubDatabase:
    return StubDatabase()


@pytest.fixture
def app(stub_database: StubDatabase) -> FastAPI:
    settings = Settings(
        app_env="test",
        docs_enabled=False,
        cors_origins=[],
    )
    return create_app(settings=settings, database=stub_database)


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as test_client:
            yield test_client
