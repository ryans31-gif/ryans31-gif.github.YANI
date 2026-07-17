"""Contract tests for operational endpoints."""

import httpx
from fastapi import FastAPI

from tests.conftest import StubDatabase


async def test_health_contract(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "api"}


async def test_liveness_does_not_touch_database(
    client: httpx.AsyncClient,
    stub_database: StubDatabase,
) -> None:
    stub_database.healthy = False

    response = await client.get("/api/v1/health/live")

    assert response.status_code == 200


async def test_readiness_succeeds_when_database_is_available(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "api"}


async def test_readiness_fails_when_database_is_unavailable(
    client: httpx.AsyncClient,
    stub_database: StubDatabase,
) -> None:
    stub_database.healthy = False

    response = await client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json() == {"detail": "Service is not ready"}


async def test_database_is_disposed_after_application_lifespan(
    app: FastAPI,
    stub_database: StubDatabase,
) -> None:
    assert stub_database.disposed is False

    async with app.router.lifespan_context(app):
        pass

    assert stub_database.disposed is True
