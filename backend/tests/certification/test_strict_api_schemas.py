"""Boundary tests for rejecting unexpected request fields."""

import pytest
from pydantic import BaseModel, ValidationError

from yani_backend.presentation.api.schemas.conversation import ChatRequest
from yani_backend.presentation.api.schemas.execution import ExecutionPlanCreate
from yani_backend.presentation.api.schemas.project import ProjectCreate


@pytest.mark.parametrize(
    "model, payload",
    [
        (ProjectCreate, {"name": "demo", "is_admin": True}),
        (
            ChatRequest,
            {
                "content": "hello",
                "project_id": "00000000-0000-0000-0000-000000000001",
                "role": "system",
            },
        ),
        (
            ExecutionPlanCreate,
            {
                "project_id": "00000000-0000-0000-0000-000000000001",
                "title": "tests",
                "purpose": "verify",
                "commands": [],
                "bypass_approval": True,
            },
        ),
    ],
)
def test_request_schemas_forbid_unknown_fields(
    model: type[BaseModel], payload: dict[str, object]
) -> None:
    with pytest.raises(ValidationError):
        model.model_validate(payload)
