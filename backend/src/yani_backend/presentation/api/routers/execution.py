"""Authenticated controlled-execution plan and job endpoints."""

from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from yani_backend.application.execution.manager import ExecutionManager
from yani_backend.application.execution.planner import CommandDraft
from yani_backend.application.execution.schemas import NetworkRequirement, ResourceLimits
from yani_backend.application.services import ExecutionService
from yani_backend.presentation.api.dependencies import (
    get_current_user_id,
    get_execution_manager,
    get_execution_service,
)
from yani_backend.presentation.api.schemas.execution import (
    CancellationResponse,
    ExecutionCommandRequest,
    ExecutionJobCreate,
    ExecutionJobResponse,
    ExecutionPlanCreate,
    ExecutionPlanResponse,
    RunnerCapabilityResponse,
    StopAllResponse,
)

router = APIRouter(prefix="/execution", tags=["execution"])


def command_drafts(commands: list[ExecutionCommandRequest]) -> tuple[CommandDraft, ...]:
    return tuple(
        CommandDraft(
            executable=command.executable,
            arguments=tuple(command.arguments),
            working_directory=command.working_directory,
            environment_variable_names=tuple(command.environment_variable_names),
            expected_output=command.expected_output,
            expected_changes=tuple(command.expected_changes),
            timeout_seconds=command.timeout_seconds,
            network=NetworkRequirement(
                required=command.network.required,
                reason=command.network.reason,
                allowed_hosts=tuple(command.network.allowed_hosts),
                credentials_required=command.network.credentials_required,
            ),
            execution_order=command.execution_order,
            stop_plan_on_failure=command.stop_plan_on_failure,
        )
        for command in commands
    )


@router.post("/plans", response_model=ExecutionPlanResponse, status_code=status.HTTP_201_CREATED)
async def create_plan(
    payload: ExecutionPlanCreate,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    execution: Annotated[ExecutionService, Depends(get_execution_service)],
) -> ExecutionPlanResponse:
    plan = await execution.create_plan(
        user_id=user_id,
        project_id=payload.project_id,
        conversation_id=payload.conversation_id,
        title=payload.title,
        purpose=payload.purpose,
        commands=command_drafts(payload.commands),
        resource_limits=ResourceLimits(**payload.resource_limits.model_dump()),
        runner_type=payload.runner_type,
    )
    return ExecutionPlanResponse.model_validate(asdict(plan))


@router.get("/plans/{plan_id}", response_model=ExecutionPlanResponse)
async def get_plan(
    plan_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    execution: Annotated[ExecutionService, Depends(get_execution_service)],
) -> ExecutionPlanResponse:
    return ExecutionPlanResponse.model_validate(asdict(await execution.get_plan(plan_id, user_id)))


@router.post("/jobs", response_model=ExecutionJobResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_job(
    payload: ExecutionJobCreate,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[ExecutionManager, Depends(get_execution_manager)],
) -> ExecutionJobResponse:
    job = await manager.queue(
        plan_id=payload.plan_id, user_id=user_id, runner_type=payload.runner_type
    )
    return ExecutionJobResponse.model_validate(asdict(job))


@router.get("/jobs/{job_id}", response_model=ExecutionJobResponse)
async def get_job(
    job_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    execution: Annotated[ExecutionService, Depends(get_execution_service)],
) -> ExecutionJobResponse:
    return ExecutionJobResponse.model_validate(asdict(await execution.get_job(job_id, user_id)))


@router.post("/jobs/{job_id}/cancel", response_model=CancellationResponse)
async def cancel_job(
    job_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[ExecutionManager, Depends(get_execution_manager)],
) -> CancellationResponse:
    return CancellationResponse(cancellation_requested=await manager.cancel(job_id, user_id))


@router.get("/history", response_model=list[ExecutionJobResponse])
async def execution_history(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    execution: Annotated[ExecutionService, Depends(get_execution_service)],
    project_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[ExecutionJobResponse]:
    return [
        ExecutionJobResponse.model_validate(asdict(job))
        for job in await execution.history(user_id, project_id, limit=limit)
    ]


@router.get("/capabilities", response_model=list[RunnerCapabilityResponse])
async def execution_capabilities(
    _user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[ExecutionManager, Depends(get_execution_manager)],
) -> list[RunnerCapabilityResponse]:
    return [
        RunnerCapabilityResponse.model_validate(asdict(capability))
        for capability in await manager.capabilities()
    ]


@router.post("/stop-all", response_model=StopAllResponse)
async def stop_all_operations(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[ExecutionManager, Depends(get_execution_manager)],
) -> StopAllResponse:
    return StopAllResponse(cancelled_jobs=await manager.stop_all(user_id))
