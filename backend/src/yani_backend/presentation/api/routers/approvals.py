"""Explicit execution-plan approval endpoints."""

from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from yani_backend.application.services import ApprovalService
from yani_backend.presentation.api.dependencies import (
    get_approval_service,
    get_current_user_id,
)
from yani_backend.presentation.api.routers.execution import command_drafts
from yani_backend.presentation.api.schemas.execution import (
    ExecutionPlanModify,
    ExecutionPlanResponse,
)

router = APIRouter(prefix="/execution/plans", tags=["execution approvals"])


@router.post("/{plan_id}/approve", response_model=ExecutionPlanResponse)
async def approve_plan(
    plan_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    approvals: Annotated[ApprovalService, Depends(get_approval_service)],
) -> ExecutionPlanResponse:
    return ExecutionPlanResponse.model_validate(asdict(await approvals.approve(plan_id, user_id)))


@router.post("/{plan_id}/reject", response_model=ExecutionPlanResponse)
async def reject_plan(
    plan_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    approvals: Annotated[ApprovalService, Depends(get_approval_service)],
) -> ExecutionPlanResponse:
    return ExecutionPlanResponse.model_validate(asdict(await approvals.reject(plan_id, user_id)))


@router.post("/{plan_id}/modify", response_model=ExecutionPlanResponse)
async def modify_plan(
    plan_id: UUID,
    payload: ExecutionPlanModify,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    approvals: Annotated[ApprovalService, Depends(get_approval_service)],
) -> ExecutionPlanResponse:
    return ExecutionPlanResponse.model_validate(
        asdict(
            await approvals.modify(
                plan_id,
                user_id,
                title=payload.title,
                purpose=payload.purpose,
                commands=command_drafts(payload.commands),
                runner_type=payload.runner_type,
            )
        )
    )
