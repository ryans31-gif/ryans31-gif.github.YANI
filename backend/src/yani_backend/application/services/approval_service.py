"""Explicit execution approval and rejection workflows."""

from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID

from yani_backend.application.execution.exceptions import (
    ExecutionConflictError,
    ExecutionDeniedError,
)
from yani_backend.application.execution.planner import CommandDraft, ExecutionPlanner
from yani_backend.application.execution.repository import ExecutionRepositoryPort
from yani_backend.application.execution.schemas import (
    ApprovalStatus,
    ExecutionPlanSpec,
    ExecutionStatus,
    RiskLevel,
    RunnerType,
)
from yani_backend.application.services.execution_service import ExecutionService


class ApprovalService:
    def __init__(
        self,
        *,
        repository: ExecutionRepositoryPort,
        execution: ExecutionService,
        planner: ExecutionPlanner,
    ) -> None:
        self._repository = repository
        self._execution = execution
        self._planner = planner

    async def approve(self, plan_id: UUID, user_id: UUID) -> ExecutionPlanSpec:
        plan = await self._execution.get_plan(plan_id, user_id)
        self._ensure_pending(plan)
        if plan.risk_level is RiskLevel.CRITICAL:
            raise ExecutionDeniedError("Critical execution plans cannot be approved")
        approved = await self._repository.set_plan_decision(
            plan_id,
            user_id,
            approval_status=ApprovalStatus.APPROVED,
            status=ExecutionStatus.APPROVED,
        )
        if approved is None:
            raise ExecutionConflictError("Execution plan changed before approval")
        return approved

    async def reject(self, plan_id: UUID, user_id: UUID) -> ExecutionPlanSpec:
        plan = await self._execution.get_plan(plan_id, user_id)
        self._ensure_pending(plan)
        rejected = await self._repository.set_plan_decision(
            plan_id,
            user_id,
            approval_status=ApprovalStatus.REJECTED,
            status=ExecutionStatus.REJECTED,
        )
        if rejected is None:
            raise ExecutionConflictError("Execution plan changed before rejection")
        return rejected

    async def modify(
        self,
        plan_id: UUID,
        user_id: UUID,
        *,
        title: str,
        purpose: str,
        commands: tuple[CommandDraft, ...],
        runner_type: RunnerType,
    ) -> ExecutionPlanSpec:
        current = await self._execution.get_plan(plan_id, user_id)
        self._ensure_pending(current)
        replacement = self._planner.create(
            user_id=user_id,
            project_id=current.project_id,
            conversation_id=current.conversation_id,
            title=title,
            purpose=purpose,
            drafts=commands,
            resource_limits=current.resource_limits,
            runner_type=runner_type,
        )
        replacement = replace(
            replacement,
            id=current.id,
            created_at=current.created_at,
            updated_at=datetime.now(UTC),
        )
        return await self._repository.replace_plan(replacement)

    @staticmethod
    def _ensure_pending(plan: ExecutionPlanSpec) -> None:
        if plan.expires_at <= datetime.now(UTC):
            raise ExecutionConflictError("Execution plan has expired")
        if plan.status is not ExecutionStatus.APPROVAL_REQUIRED:
            raise ExecutionConflictError(f"Plan cannot be changed from {plan.status.value}")
