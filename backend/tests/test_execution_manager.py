"""Execution lifecycle tests using the deterministic mock runner."""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from yani_backend.application.execution import (
    ApprovalStatus,
    ExecutionManager,
    ExecutionPlanner,
    ExecutionStatus,
    ExecutionStream,
    RunnerType,
)
from yani_backend.application.execution.planner import CommandDraft
from yani_backend.application.execution.runners import MockRunner
from yani_backend.application.execution.schemas import (
    ExecutionArtifactRecord,
    ExecutionEvent,
    ExecutionJobRecord,
    ExecutionPlanSpec,
    PermissionGrantRecord,
)
from yani_backend.application.execution.security import PathGuard
from yani_backend.application.execution.validator import ExecutionValidator


class MemoryExecutionRepository:
    def __init__(self) -> None:
        self.plans: dict[UUID, ExecutionPlanSpec] = {}
        self.jobs: dict[UUID, ExecutionJobRecord] = {}
        self.events: dict[UUID, list[ExecutionEvent]] = {}
        self.grants: dict[UUID, PermissionGrantRecord] = {}
        self.artifacts: dict[UUID, list[ExecutionArtifactRecord]] = {}

    async def create_plan(self, plan: ExecutionPlanSpec) -> ExecutionPlanSpec:
        self.plans[plan.id] = plan
        return plan

    async def replace_plan(self, plan: ExecutionPlanSpec) -> ExecutionPlanSpec:
        self.plans[plan.id] = plan
        return plan

    async def get_plan(self, plan_id: UUID, user_id: UUID) -> ExecutionPlanSpec | None:
        plan = self.plans.get(plan_id)
        return plan if plan is not None and plan.user_id == user_id else None

    async def set_plan_decision(
        self,
        plan_id: UUID,
        user_id: UUID,
        *,
        approval_status: ApprovalStatus,
        status: ExecutionStatus,
    ) -> ExecutionPlanSpec | None:
        plan = await self.get_plan(plan_id, user_id)
        if plan is None:
            return None
        plan = replace(
            plan,
            approval_status=approval_status,
            status=status,
            commands=tuple(
                replace(
                    command,
                    approval_status=approval_status,
                    execution_status=status,
                )
                for command in plan.commands
            ),
        )
        self.plans[plan_id] = plan
        return plan

    async def set_plan_status(self, plan_id: UUID, *, status: ExecutionStatus) -> None:
        self.plans[plan_id] = replace(self.plans[plan_id], status=status)

    async def create_job(
        self, *, plan_id: UUID, user_id: UUID, runner_type: RunnerType
    ) -> ExecutionJobRecord | None:
        if await self.get_plan(plan_id, user_id) is None:
            return None
        job = ExecutionJobRecord(
            id=uuid4(),
            plan_id=plan_id,
            runner_type=runner_type,
            status=ExecutionStatus.QUEUED,
            queued_at=datetime.now(UTC),
        )
        self.jobs[job.id] = job
        return job

    async def get_job(self, job_id: UUID, user_id: UUID) -> ExecutionJobRecord | None:
        job = self.jobs.get(job_id)
        if job is None:
            return None
        plan = await self.get_plan(job.plan_id, user_id)
        return job if plan is not None else None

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
    ) -> None:
        current = self.jobs[job_id]
        self.jobs[job_id] = replace(
            current,
            status=status,
            started_at=started_at or current.started_at,
            completed_at=completed_at or current.completed_at,
            cancelled_at=cancelled_at or current.cancelled_at,
            exit_code=exit_code,
            failure_reason=failure_reason,
            output_truncated=current.output_truncated or output_truncated,
        )

    async def update_command(
        self,
        command_id: UUID,
        *,
        status: ExecutionStatus,
        exit_code: int | None,
        duration_ms: int | None,
    ) -> None:
        for plan_id, plan in self.plans.items():
            commands = tuple(
                replace(
                    command,
                    execution_status=status,
                    exit_code=exit_code,
                    duration_ms=duration_ms,
                )
                if command.id == command_id
                else command
                for command in plan.commands
            )
            self.plans[plan_id] = replace(plan, commands=commands)

    async def append_event(self, event: ExecutionEvent) -> None:
        self.events.setdefault(event.job_id, []).append(event)

    async def list_events(self, job_id: UUID, user_id: UUID) -> tuple[ExecutionEvent, ...]:
        if await self.get_job(job_id, user_id) is None:
            return ()
        return tuple(self.events.get(job_id, ()))

    async def list_history(
        self, user_id: UUID, project_id: UUID | None, *, limit: int
    ) -> tuple[ExecutionJobRecord, ...]:
        return tuple(self.jobs.values())[:limit]

    async def active_job_ids(self, user_id: UUID) -> tuple[UUID, ...]:
        active: list[UUID] = []
        for job in self.jobs.values():
            if job.status in {ExecutionStatus.QUEUED, ExecutionStatus.RUNNING} and (
                await self.get_job(job.id, user_id) is not None
            ):
                active.append(job.id)
        return tuple(active)

    async def list_grants(
        self, user_id: UUID, project_id: UUID | None
    ) -> tuple[PermissionGrantRecord, ...]:
        return tuple(grant for grant in self.grants.values() if grant.user_id == user_id)

    async def add_grant(self, grant: PermissionGrantRecord) -> PermissionGrantRecord:
        self.grants[grant.id] = grant
        return grant

    async def consume_grant(self, grant_id: UUID, user_id: UUID) -> bool:
        grant = self.grants.get(grant_id)
        if grant is None or grant.user_id != user_id:
            return False
        self.grants[grant_id] = replace(grant, use_count=grant.use_count + 1)
        return True

    async def revoke_grant(self, grant_id: UUID, user_id: UUID, revoked_at: datetime) -> bool:
        grant = self.grants.get(grant_id)
        if grant is None or grant.user_id != user_id:
            return False
        self.grants[grant_id] = replace(grant, revoked_at=revoked_at)
        return True

    async def add_artifact(self, artifact: ExecutionArtifactRecord) -> ExecutionArtifactRecord:
        self.artifacts.setdefault(artifact.job_id, []).append(artifact)
        return artifact

    async def list_artifacts(
        self, job_id: UUID, user_id: UUID
    ) -> tuple[ExecutionArtifactRecord, ...]:
        return tuple(self.artifacts.get(job_id, ()))


def approved_plan(repository: MemoryExecutionRepository, workspace: Path) -> ExecutionPlanSpec:
    plan = ExecutionPlanner(validator=ExecutionValidator(path_guard=PathGuard(workspace))).create(
        user_id=uuid4(),
        project_id=uuid4(),
        conversation_id=None,
        title="Run tests",
        purpose="Verify the project",
        drafts=(CommandDraft(executable="pytest"),),
    )
    plan = replace(
        plan,
        approval_status=ApprovalStatus.APPROVED,
        status=ExecutionStatus.APPROVED,
        commands=tuple(
            replace(
                command,
                approval_status=ApprovalStatus.APPROVED,
                execution_status=ExecutionStatus.APPROVED,
            )
            for command in plan.commands
        ),
    )
    repository.plans[plan.id] = plan
    return plan


async def test_mock_execution_streams_in_order_and_redacts(tmp_path: Path) -> None:
    repository = MemoryExecutionRepository()
    plan = approved_plan(repository, tmp_path)
    manager = ExecutionManager(
        repository=repository,
        validator=ExecutionValidator(path_guard=PathGuard(tmp_path)),
        runners={
            RunnerType.MOCK: MockRunner(chunks=((ExecutionStream.STDOUT, "token=secret-value\n"),))
        },
        workspace_root=tmp_path,
        default_runner=RunnerType.MOCK,
    )
    job = await manager.queue(plan_id=plan.id, user_id=plan.user_id)
    events = [event async for event in manager.stream(job.id, plan.user_id)]
    assert [event.sequence_number for event in events] == list(range(1, len(events) + 1))
    assert events[-1].event.value == "completed"
    assert "secret-value" not in "".join(event.content for event in events)
    assert repository.jobs[job.id].status is ExecutionStatus.COMPLETED


async def test_cancellation_and_stop_all_mark_jobs_cancelled(tmp_path: Path) -> None:
    repository = MemoryExecutionRepository()
    plan = approved_plan(repository, tmp_path)
    manager = ExecutionManager(
        repository=repository,
        validator=ExecutionValidator(path_guard=PathGuard(tmp_path)),
        runners={
            RunnerType.MOCK: MockRunner(
                chunks=((ExecutionStream.STDOUT, "later"),), delay_seconds=0.2
            )
        },
        workspace_root=tmp_path,
        default_runner=RunnerType.MOCK,
    )
    job = await manager.queue(plan_id=plan.id, user_id=plan.user_id)
    await asyncio.sleep(0.01)
    assert await manager.stop_all(plan.user_id) == 1
    events = [event async for event in manager.stream(job.id, plan.user_id)]
    assert events[-1].event.value == "cancelled"
    assert repository.jobs[job.id].status is ExecutionStatus.CANCELLED
