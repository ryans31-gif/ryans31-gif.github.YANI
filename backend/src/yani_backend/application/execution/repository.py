"""Persistence contract for controlled execution."""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from yani_backend.application.execution.schemas import (
    ApprovalStatus,
    ExecutionArtifactRecord,
    ExecutionEvent,
    ExecutionJobRecord,
    ExecutionPlanSpec,
    ExecutionStatus,
    PermissionGrantRecord,
    RunnerType,
)


class ExecutionRepositoryPort(Protocol):
    async def create_plan(self, plan: ExecutionPlanSpec) -> ExecutionPlanSpec: ...
    async def replace_plan(self, plan: ExecutionPlanSpec) -> ExecutionPlanSpec: ...
    async def get_plan(self, plan_id: UUID, user_id: UUID) -> ExecutionPlanSpec | None: ...
    async def set_plan_decision(
        self,
        plan_id: UUID,
        user_id: UUID,
        *,
        approval_status: ApprovalStatus,
        status: ExecutionStatus,
    ) -> ExecutionPlanSpec | None: ...
    async def set_plan_status(self, plan_id: UUID, *, status: ExecutionStatus) -> None: ...
    async def create_job(
        self, *, plan_id: UUID, user_id: UUID, runner_type: RunnerType
    ) -> ExecutionJobRecord | None: ...
    async def get_job(self, job_id: UUID, user_id: UUID) -> ExecutionJobRecord | None: ...
    async def update_job(
        self,
        job_id: UUID,
        *,
        status: ExecutionStatus,
        started_at: datetime | None = None,
        completed_at: datetime | None = None,
        cancelled_at: datetime | None = None,
        exit_code: int | None = None,
        failure_reason: str | None = None,
        output_truncated: bool = False,
    ) -> None: ...
    async def update_command(
        self,
        command_id: UUID,
        *,
        status: ExecutionStatus,
        exit_code: int | None,
        duration_ms: int | None,
    ) -> None: ...
    async def append_event(self, event: ExecutionEvent) -> None: ...
    async def list_events(self, job_id: UUID, user_id: UUID) -> tuple[ExecutionEvent, ...]: ...
    async def list_history(
        self, user_id: UUID, project_id: UUID | None, *, limit: int
    ) -> tuple[ExecutionJobRecord, ...]: ...
    async def active_job_ids(self, user_id: UUID) -> tuple[UUID, ...]: ...
    async def list_grants(
        self, user_id: UUID, project_id: UUID | None
    ) -> tuple[PermissionGrantRecord, ...]: ...
    async def add_grant(self, grant: PermissionGrantRecord) -> PermissionGrantRecord: ...
    async def consume_grant(self, grant_id: UUID, user_id: UUID) -> bool: ...
    async def revoke_grant(self, grant_id: UUID, user_id: UUID, revoked_at: datetime) -> bool: ...
    async def add_artifact(self, artifact: ExecutionArtifactRecord) -> ExecutionArtifactRecord: ...
    async def list_artifacts(
        self, job_id: UUID, user_id: UUID
    ) -> tuple[ExecutionArtifactRecord, ...]: ...
