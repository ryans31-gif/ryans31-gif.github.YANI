"""Focused contracts for presentation error handling and resource placeholders."""

from collections.abc import AsyncIterator
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import APIRouter, FastAPI, HTTPException

from yani_backend.application.context import get_request_id
from yani_backend.application.errors import AuthenticationError
from yani_backend.presentation.api.errors import register_exception_handlers
from yani_backend.presentation.api.middleware import REQUEST_ID_HEADER, RequestIdMiddleware
from yani_backend.presentation.api.routers.auth import router as auth_router
from yani_backend.presentation.api.routers.conversations import router as conversations_router
from yani_backend.presentation.api.routers.permissions import router as permissions_router
from yani_backend.presentation.api.routers.projects import router as projects_router
from yani_backend.presentation.api.routers.roles import router as roles_router
from yani_backend.presentation.api.routers.tasks import router as tasks_router
from yani_backend.presentation.api.routers.users import router as users_router


@pytest.fixture
def foundation_app() -> FastAPI:
    """Build a minimal app without depending on the shared composition root."""
    app = FastAPI()
    app.add_middleware(RequestIdMiddleware)
    register_exception_handlers(app)

    api_router = APIRouter(prefix="/api/v1")
    for router in (
        auth_router,
        users_router,
        projects_router,
        conversations_router,
        tasks_router,
        roles_router,
        permissions_router,
    ):
        api_router.include_router(router)

    @api_router.get("/context")
    async def context_probe() -> dict[str, str | None]:
        return {"request_id": get_request_id()}

    @api_router.get("/authorized")
    async def auth_probe() -> None:
        raise AuthenticationError()

    @api_router.get("/http-error")
    async def http_error_probe() -> None:
        raise HTTPException(status_code=409, detail="Resource conflict")

    @api_router.get("/validated/{item_id}")
    async def validation_probe(item_id: int) -> dict[str, int]:
        return {"item_id": item_id}

    app.include_router(api_router)
    return app


@pytest.fixture
async def foundation_client(foundation_app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=foundation_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


async def test_request_id_is_bound_and_echoed(foundation_client: httpx.AsyncClient) -> None:
    request_id = "client-request.123"

    response = await foundation_client.get(
        "/api/v1/context",
        headers={REQUEST_ID_HEADER: request_id},
    )

    assert response.status_code == 200
    assert response.headers[REQUEST_ID_HEADER] == request_id
    assert response.json() == {"request_id": request_id}
    assert get_request_id() is None


async def test_unsafe_request_id_is_replaced(foundation_client: httpx.AsyncClient) -> None:
    response = await foundation_client.get(
        "/api/v1/context",
        headers={REQUEST_ID_HEADER: "unsafe request id"},
    )

    generated_id = response.headers[REQUEST_ID_HEADER]
    assert UUID(generated_id).version == 4
    assert response.json() == {"request_id": generated_id}


@pytest.mark.parametrize(
    ("path", "feature"),
    [
        ("/api/v1/users", "users.list"),
        ("/api/v1/conversations", "conversations.list"),
        ("/api/v1/tasks", "tasks.list"),
        ("/api/v1/roles", "roles.list"),
        ("/api/v1/permissions", "permissions.list"),
    ],
)
async def test_resource_stubs_return_typed_problem_details(
    foundation_client: httpx.AsyncClient,
    path: str,
    feature: str,
) -> None:
    request_id = str(uuid4())

    response = await foundation_client.get(path, headers={REQUEST_ID_HEADER: request_id})

    assert response.status_code == 501
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == {
        "type": "urn:yani:error:feature_unavailable",
        "title": "Not Implemented",
        "status": 501,
        "detail": f"{feature} is not available yet",
        "instance": path,
        "code": "feature_unavailable",
        "request_id": request_id,
    }


async def test_project_list_requires_authentication(
    foundation_client: httpx.AsyncClient,
) -> None:
    response = await foundation_client.get("/api/v1/projects")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json()["code"] == "http_401"


async def test_auth_refresh_stub_reserves_typed_contract(
    foundation_client: httpx.AsyncClient,
) -> None:
    response = await foundation_client.post(
        "/api/v1/auth/token/refresh",
        json={"refresh_token": "not-a-real-token"},
    )

    assert response.status_code == 501
    assert response.json()["code"] == "feature_unavailable"
    assert response.json()["detail"] == "auth.refresh_token is not available yet"


async def test_authentication_error_sets_bearer_challenge(
    foundation_client: httpx.AsyncClient,
) -> None:
    response = await foundation_client.get("/api/v1/authorized")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json()["code"] == "authentication_failed"


async def test_http_errors_use_problem_details(foundation_client: httpx.AsyncClient) -> None:
    response = await foundation_client.get("/api/v1/http-error")

    assert response.status_code == 409
    assert response.json()["code"] == "http_409"
    assert response.json()["detail"] == "Resource conflict"


async def test_validation_errors_have_safe_field_details(
    foundation_client: httpx.AsyncClient,
) -> None:
    response = await foundation_client.get("/api/v1/validated/not-an-integer")

    assert response.status_code == 422
    problem = response.json()
    assert problem["code"] == "request_validation_failed"
    assert problem["errors"] == [
        {
            "location": ["path", "item_id"],
            "message": "Input should be a valid integer, unable to parse string as an integer",
            "code": "int_parsing",
        }
    ]
