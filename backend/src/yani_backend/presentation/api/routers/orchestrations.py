"""Authenticated orchestration lifecycle endpoints."""

from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from yani_backend.application.orchestration.manager import OrchestrationManager
from yani_backend.application.orchestration.schemas import TaskRecord
from yani_backend.application.services import ProjectService
from yani_backend.presentation.api.dependencies import (
    get_current_user_id,
    get_orchestration_manager,
    get_project_service,
)
from yani_backend.presentation.api.schemas.orchestration import (
    EventResponse,
    FinalResultResponse,
    OrchestrationChangeRequest,
    OrchestrationCreate,
    OrchestrationResponse,
    TaskResponse,
)

router = APIRouter(prefix="/orchestrations", tags=["orchestrations"])


@router.post("", response_model=OrchestrationResponse, status_code=status.HTTP_201_CREATED)
async def create_orchestration(
    payload: OrchestrationCreate,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> OrchestrationResponse:
    await projects.get(payload.project_id, user_id)
    return OrchestrationResponse.model_validate(
        asdict(await manager.create(**payload.model_dump(), user_id=user_id))
    )


@router.get("", response_model=list[OrchestrationResponse])
async def list_orchestrations(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
    project_id: UUID | None = None,
) -> list[OrchestrationResponse]:
    return [
        OrchestrationResponse.model_validate(asdict(item))
        for item in await manager.list(user_id, project_id)
    ]


@router.get("/{run_id}", response_model=OrchestrationResponse)
async def get_orchestration(
    run_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> OrchestrationResponse:
    return OrchestrationResponse.model_validate(asdict(await manager.get(run_id, user_id)))


def _task_response(task: TaskRecord) -> TaskResponse:
    return TaskResponse(
        id=task.spec.task_id,
        orchestration_run_id=task.orchestration_run_id,
        parent_task_id=task.spec.parent_task_id,
        title=task.spec.title,
        description=task.spec.description,
        required_capabilities=list(task.spec.required_capabilities),
        assigned_agent_id=task.assigned_agent_id,
        expected_output=task.spec.expected_output,
        dependencies=list(task.spec.dependencies),
        priority=task.spec.priority,
        risk_level=task.spec.risk_level,
        status=task.spec.status,
        retry_count=task.retry_count,
        maximum_retries=task.spec.maximum_retries,
        timeout_seconds=task.spec.timeout_seconds,
        started_at=task.started_at,
        completed_at=task.completed_at,
    )


@router.get("/{run_id}/tasks", response_model=list[TaskResponse])
async def orchestration_tasks(
    run_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> list[TaskResponse]:
    return [_task_response(task) for task in await manager.tasks(run_id, user_id)]


@router.get("/{run_id}/events", response_model=list[EventResponse])
async def orchestration_events(
    run_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> list[EventResponse]:
    return [
        EventResponse.model_validate(asdict(event))
        for event in await manager.events(run_id, user_id)
    ]


@router.post(
    "/{run_id}/start", response_model=OrchestrationResponse, status_code=status.HTTP_202_ACCEPTED
)
async def start_orchestration(
    run_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> OrchestrationResponse:
    return OrchestrationResponse.model_validate(asdict(await manager.start(run_id, user_id)))


@router.post(
    "/{run_id}/approve", response_model=OrchestrationResponse, status_code=status.HTTP_202_ACCEPTED
)
async def approve_orchestration(
    run_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> OrchestrationResponse:
    return OrchestrationResponse.model_validate(asdict(await manager.approve(run_id, user_id)))


@router.post("/{run_id}/request-changes", response_model=OrchestrationResponse)
async def request_orchestration_changes(
    run_id: UUID,
    payload: OrchestrationChangeRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> OrchestrationResponse:
    return OrchestrationResponse.model_validate(
        asdict(await manager.request_changes(run_id, user_id, payload.feedback))
    )


@router.post("/{run_id}/pause", response_model=OrchestrationResponse)
async def pause_orchestration(
    run_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> OrchestrationResponse:
    return OrchestrationResponse.model_validate(asdict(await manager.pause(run_id, user_id)))


@router.post("/{run_id}/resume", response_model=OrchestrationResponse)
async def resume_orchestration(
    run_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> OrchestrationResponse:
    return OrchestrationResponse.model_validate(asdict(await manager.resume(run_id, user_id)))


@router.post("/{run_id}/cancel", response_model=OrchestrationResponse)
async def cancel_orchestration(
    run_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> OrchestrationResponse:
    return OrchestrationResponse.model_validate(asdict(await manager.cancel(run_id, user_id)))


@router.get("/{run_id}/results", response_model=FinalResultResponse | None)
async def orchestration_result(
    run_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> FinalResultResponse | None:
    result = await manager.unified_result(run_id, user_id)
    return FinalResultResponse.model_validate(asdict(result)) if result else None
