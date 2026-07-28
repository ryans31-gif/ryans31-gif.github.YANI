"""Task graph and task recovery endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from yani_backend.application.orchestration.manager import OrchestrationManager
from yani_backend.presentation.api.dependencies import (
    get_current_user_id,
    get_orchestration_manager,
)
from yani_backend.presentation.api.schemas.orchestration import TaskReassignRequest, TaskResponse

router = APIRouter(prefix="/agent-tasks", tags=["agent-tasks"])


@router.get("/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> TaskResponse:
    for run in await manager.list(user_id):
        for task in await manager.tasks(run.id, user_id):
            if task.spec.task_id == task_id:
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
    from yani_backend.application.errors import ResourceNotFoundError

    raise ResourceNotFoundError("AgentTask", str(task_id))


@router.post("/{task_id}/retry", response_model=TaskResponse)
async def retry_task(
    task_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> TaskResponse:
    task = await manager.retry_task(task_id, user_id)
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


@router.post("/{task_id}/reassign", response_model=TaskResponse)
async def reassign_task(
    task_id: UUID,
    payload: TaskReassignRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> TaskResponse:
    task = await manager.reassign_task(task_id, user_id, payload.agent_id)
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
