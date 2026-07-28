"""Authenticated project workspace endpoints."""

from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from yani_backend.application.services import ProjectService
from yani_backend.application.services.project_service import ProjectRecord
from yani_backend.presentation.api.dependencies import get_current_user_id, get_project_service
from yani_backend.presentation.api.schemas.conversation import ConversationResponse
from yani_backend.presentation.api.schemas.project import (
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
)

router = APIRouter(prefix="/projects", tags=["projects"])


def _response(project: ProjectRecord) -> ProjectResponse:
    values = asdict(project)
    values["technology_stack"] = list(project.technology_stack)
    values["recommended_next_action"] = (
        "Continue your latest engineering conversation"
        if project.recent_conversation_id
        else "Start an engineering conversation"
    )
    return ProjectResponse(**values)


@router.get("", response_model=list[ProjectResponse])
async def list_projects(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
) -> list[ProjectResponse]:
    return [_response(project) for project in await projects.list(user_id)]


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
) -> ProjectResponse:
    project = await projects.create(
        user_id=user_id,
        name=payload.name,
        description=payload.description,
        problem_statement=payload.problem_statement,
        intended_users=payload.intended_users,
        requirements=payload.requirements,
        technology_stack=tuple(item.strip() for item in payload.technology_stack if item.strip()),
        stage=payload.stage,
        learning_mode=payload.learning_mode,
    )
    return _response(project)


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
) -> ProjectResponse:
    return _response(await projects.get(project_id, user_id))


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: UUID,
    payload: ProjectUpdate,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
) -> ProjectResponse:
    del payload
    return _response(await projects.archive(project_id, user_id))


@router.get("/{project_id}/conversations", response_model=list[ConversationResponse])
async def list_project_conversations(
    project_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
) -> list[ConversationResponse]:
    return [
        ConversationResponse(**asdict(conversation))
        for conversation in await projects.conversations(project_id, user_id)
    ]
