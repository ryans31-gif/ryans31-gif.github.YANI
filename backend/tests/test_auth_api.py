"""Integrated contracts for bearer-token authentication dependencies."""

from typing import cast

import httpx
from fastapi import FastAPI

from yani_backend.application.ports.security import AccessTokenServicePort
from yani_backend.application.security import AuthPrincipal


def _token_service(app: FastAPI) -> AccessTokenServicePort:
    return cast(AccessTokenServicePort, app.state.access_token_service)


async def test_session_returns_validated_jwt_principal(
    app: FastAPI,
    client: httpx.AsyncClient,
) -> None:
    token = _token_service(app).issue_access_token(
        AuthPrincipal(
            subject="user-123",
            roles=frozenset({"member", "owner"}),
            permissions=frozenset({"project:read", "project:write"}),
        )
    )

    response = await client.get(
        "/api/v1/auth/session",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "subject": "user-123",
        "roles": ["member", "owner"],
        "permissions": ["project:read", "project:write"],
    }


async def test_session_rejects_missing_bearer_token(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/auth/session")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json()["code"] == "http_401"


async def test_session_rejects_invalid_bearer_token(client: httpx.AsyncClient) -> None:
    response = await client.get(
        "/api/v1/auth/session",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json()["code"] == "invalid_access_token"
