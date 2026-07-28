"""Factory for consistent milestone resource API placeholders."""

from http import HTTPStatus
from typing import Any, Never
from uuid import UUID

from fastapi import APIRouter

from yani_backend.application.errors import FeatureUnavailableError
from yani_backend.presentation.api.errors import problem_response


def _unavailable(resource: str, operation: str) -> Never:
    raise FeatureUnavailableError(f"{resource}.{operation}")


def create_resource_stub_router(resource: str) -> APIRouter:
    """Create an explicit CRUD-shaped API that remains unavailable this milestone."""
    router = APIRouter(prefix=f"/{resource}", tags=[resource])
    unavailable: dict[int | str, dict[str, Any]] = {
        HTTPStatus.NOT_IMPLEMENTED: problem_response(
            HTTPStatus.NOT_IMPLEMENTED,
            f"The {resource} service is reserved for a later milestone",
        )
    }

    @router.get(
        "",
        response_model=None,
        responses=unavailable,
        operation_id=f"list_{resource}",
        summary=f"List {resource}",
    )
    async def list_resources() -> Never:
        _unavailable(resource, "list")

    @router.post(
        "",
        response_model=None,
        status_code=HTTPStatus.CREATED,
        responses=unavailable,
        operation_id=f"create_{resource}",
        summary=f"Create a {resource.removesuffix('s')}",
    )
    async def create_resource() -> Never:
        _unavailable(resource, "create")

    @router.get(
        "/{resource_id}",
        response_model=None,
        responses=unavailable,
        operation_id=f"get_{resource}",
        summary=f"Get a {resource.removesuffix('s')}",
    )
    async def get_resource(resource_id: UUID) -> Never:
        del resource_id
        _unavailable(resource, "get")

    @router.patch(
        "/{resource_id}",
        response_model=None,
        responses=unavailable,
        operation_id=f"update_{resource}",
        summary=f"Update a {resource.removesuffix('s')}",
    )
    async def update_resource(resource_id: UUID) -> Never:
        del resource_id
        _unavailable(resource, "update")

    @router.delete(
        "/{resource_id}",
        response_model=None,
        status_code=HTTPStatus.NO_CONTENT,
        responses=unavailable,
        operation_id=f"delete_{resource}",
        summary=f"Delete a {resource.removesuffix('s')}",
    )
    async def delete_resource(resource_id: UUID) -> Never:
        del resource_id
        _unavailable(resource, "delete")

    return router
