"""SQLAlchemy adapter for controlled execution history."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from yani_backend.application.execution.schemas import (
    ApprovalStatus,
    CommandCategory,
    ExecutionArtifactRecord,
    ExecutionCommandSpec,
    ExecutionEvent,
    ExecutionEventType,
    ExecutionJobRecord,
    ExecutionPlanSpec,
    ExecutionStatus,
    ExecutionStream,
    NetworkRequirement,
    PermissionGrantRecord,
    PermissionScope,
    ResourceLimits,
    RiskLevel,
    RunnerType,
)
from yani_backend.infrastructure.database import Database
from yani_backend.infrastructure.database.models import (
    ExecutionArtifact,
    ExecutionCommand,
    ExecutionJob,
    ExecutionLog,
    ExecutionPlan,
    PermissionGrant,
)


def _strings(value: Any) -> tuple[str, ...]:
    return tuple(str(item) for item in value) if isinstance(value, list) else ()


def _command_record(model: ExecutionCommand) -> ExecutionCommandSpec:
    return ExecutionCommandSpec(
        id=model.id,
        executable=model.executable,
        arguments=_strings(model.arguments),
        working_directory=model.working_directory,
        environment_variable_names=_strings(model.environment_variable_names),
        expected_output=model.expected_output,
        expected_changes=_strings(model.expected_changes),
        timeout_seconds=model.timeout_seconds,
        network=NetworkRequirement(
            required=model.network_required,
            reason=model.network_reason,
            allowed_hosts=_strings(model.network_hosts),
            credentials_required=model.network_credentials_required,
        ),
        risk_level=RiskLevel(model.risk_level),
        category=CommandCategory(model.category),
        execution_order=model.sequence_number,
        stop_plan_on_failure=model.stop_plan_on_failure,
        approval_status=ApprovalStatus(model.approval_status),
        execution_status=ExecutionStatus(model.execution_status),
        exit_code=model.exit_code,
        duration_ms=model.duration_ms,
    )


def _plan_record(model: ExecutionPlan) -> ExecutionPlanSpec:
    limits = model.resource_limits
    return ExecutionPlanSpec(
        id=model.id,
        user_id=model.user_id,
        project_id=model.project_id,
        conversation_id=model.conversation_id,
        title=model.title,
        purpose=model.purpose,
        commands=tuple(_command_record(command) for command in model.commands),
        risk_level=RiskLevel(model.risk_level),
        expected_changes=_strings(model.expected_changes),
        network=NetworkRequirement(
            required=model.network_required,
            reason=model.network_reason,
            allowed_hosts=_strings(model.network_hosts),
            credentials_required=model.network_credentials_required,
        ),
        environment_requirements=_strings(model.environment_requirements),
        timeout_seconds=model.timeout_seconds,
        resource_limits=ResourceLimits(
            cpu_count=float(limits.get("cpu_count", 1.0)),
            memory_mb=int(limits.get("memory_mb", 512)),
            process_count=int(limits.get("process_count", 128)),
            output_bytes=int(limits.get("output_bytes", 1_000_000)),
        ),
        approval_status=ApprovalStatus(model.approval_status),
        status=ExecutionStatus(model.status),
        created_at=model.created_at,
        expires_at=model.expires_at,
        updated_at=model.updated_at,
    )


def _job_record(model: ExecutionJob) -> ExecutionJobRecord:
    return ExecutionJobRecord(
        id=model.id,
        plan_id=model.plan_id,
        runner_type=RunnerType(model.runner_type),
        status=ExecutionStatus(model.status),
        queued_at=model.queued_at,
        started_at=model.started_at,
        completed_at=model.completed_at,
        cancelled_at=model.cancelled_at,
        exit_code=model.exit_code,
        failure_reason=model.failure_reason,
        output_truncated=model.output_truncated,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def _grant_record(model: PermissionGrant) -> PermissionGrantRecord:
    return PermissionGrantRecord(
        id=model.id,
        user_id=model.user_id,
        project_id=model.project_id,
        capability=model.capability,
        scope=PermissionScope(model.scope),
        allowed_categories=tuple(
            CommandCategory(item) for item in _strings(model.allowed_categories)
        ),
        allowed_directories=_strings(model.allowed_directories),
        network_allowed=model.network_allowed,
        modifications_allowed=model.modifications_allowed,
        expires_at=model.expires_at,
        maximum_uses=model.maximum_uses,
        use_count=model.use_count,
        revoked_at=model.revoked_at,
        created_at=model.created_at,
    )


class SQLAlchemyExecutionRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    @staticmethod
    def _plan_model(plan: ExecutionPlanSpec) -> ExecutionPlan:
        return ExecutionPlan(
            id=plan.id,
            user_id=plan.user_id,
            project_id=plan.project_id,
            conversation_id=plan.conversation_id,
            title=plan.title,
            purpose=plan.purpose,
            risk_level=plan.risk_level.value,
            expected_changes=list(plan.expected_changes),
            network_required=plan.network.required,
            network_reason=plan.network.reason,
            network_hosts=list(plan.network.allowed_hosts),
            network_credentials_required=plan.network.credentials_required,
            environment_requirements=list(plan.environment_requirements),
            timeout_seconds=plan.timeout_seconds,
            resource_limits={
                "cpu_count": plan.resource_limits.cpu_count,
                "memory_mb": plan.resource_limits.memory_mb,
                "process_count": plan.resource_limits.process_count,
                "output_bytes": plan.resource_limits.output_bytes,
            },
            approval_status=plan.approval_status.value,
            status=plan.status.value,
            expires_at=plan.expires_at,
            created_at=plan.created_at,
            updated_at=plan.updated_at or plan.created_at,
            commands=[
                ExecutionCommand(
                    id=command.id,
                    sequence_number=command.execution_order,
                    executable=command.executable,
                    arguments=list(command.arguments),
                    working_directory=command.working_directory,
                    environment_variable_names=list(command.environment_variable_names),
                    category=command.category.value,
                    risk_level=command.risk_level.value,
                    expected_output=command.expected_output,
                    expected_changes=list(command.expected_changes),
                    timeout_seconds=command.timeout_seconds,
                    network_required=command.network.required,
                    network_reason=command.network.reason,
                    network_hosts=list(command.network.allowed_hosts),
                    network_credentials_required=command.network.credentials_required,
                    stop_plan_on_failure=command.stop_plan_on_failure,
                    approval_status=command.approval_status.value,
                    execution_status=command.execution_status.value,
                    exit_code=command.exit_code,
                    duration_ms=command.duration_ms,
                )
                for command in plan.commands
            ],
        )

    async def create_plan(self, plan: ExecutionPlanSpec) -> ExecutionPlanSpec:
        model = self._plan_model(plan)
        async with self._database.session() as session:
            session.add(model)
            await session.commit()
        return plan

    async def replace_plan(self, plan: ExecutionPlanSpec) -> ExecutionPlanSpec:
        async with self._database.session() as session:
            current = await session.scalar(
                select(ExecutionPlan)
                .where(ExecutionPlan.id == plan.id, ExecutionPlan.user_id == plan.user_id)
                .options(selectinload(ExecutionPlan.commands))
            )
            if current is None:
                return plan
            await session.delete(current)
            await session.flush()
            session.add(self._plan_model(plan))
            await session.commit()
        return plan

    async def get_plan(self, plan_id: UUID, user_id: UUID) -> ExecutionPlanSpec | None:
        async with self._database.session() as session:
            model = await session.scalar(
                select(ExecutionPlan)
                .where(ExecutionPlan.id == plan_id, ExecutionPlan.user_id == user_id)
                .options(selectinload(ExecutionPlan.commands))
            )
            return _plan_record(model) if model is not None else None

    async def set_plan_decision(
        self,
        plan_id: UUID,
        user_id: UUID,
        *,
        approval_status: ApprovalStatus,
        status: ExecutionStatus,
    ) -> ExecutionPlanSpec | None:
        async with self._database.session() as session:
            model = await session.scalar(
                select(ExecutionPlan)
                .where(ExecutionPlan.id == plan_id, ExecutionPlan.user_id == user_id)
                .options(selectinload(ExecutionPlan.commands))
            )
            if model is None:
                return None
            model.approval_status = approval_status.value
            model.status = status.value
            for command in model.commands:
                command.approval_status = approval_status.value
                if approval_status is ApprovalStatus.APPROVED:
                    command.execution_status = ExecutionStatus.APPROVED.value
                elif approval_status is ApprovalStatus.REJECTED:
                    command.execution_status = ExecutionStatus.REJECTED.value
            await session.commit()
            await session.refresh(model)
            return _plan_record(model)

    async def set_plan_status(self, plan_id: UUID, *, status: ExecutionStatus) -> None:
        async with self._database.session() as session:
            model = await session.get(ExecutionPlan, plan_id)
            if model is not None:
                model.status = status.value
                await session.commit()

    async def create_job(
        self, *, plan_id: UUID, user_id: UUID, runner_type: RunnerType
    ) -> ExecutionJobRecord | None:
        now = datetime.now(UTC)
        async with self._database.session() as session:
            allowed = await session.scalar(
                select(ExecutionPlan.id).where(
                    ExecutionPlan.id == plan_id, ExecutionPlan.user_id == user_id
                )
            )
            if allowed is None:
                return None
            model = ExecutionJob(
                plan_id=plan_id,
                runner_type=runner_type.value,
                status=ExecutionStatus.QUEUED.value,
                queued_at=now,
                output_truncated=False,
            )
            session.add(model)
            await session.commit()
            await session.refresh(model)
            return _job_record(model)

    async def get_job(self, job_id: UUID, user_id: UUID) -> ExecutionJobRecord | None:
        async with self._database.session() as session:
            model = await session.scalar(
                select(ExecutionJob)
                .join(ExecutionPlan, ExecutionJob.plan_id == ExecutionPlan.id)
                .where(ExecutionJob.id == job_id, ExecutionPlan.user_id == user_id)
            )
            return _job_record(model) if model is not None else None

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
        async with self._database.session() as session:
            model = await session.get(ExecutionJob, job_id)
            if model is None:
                return
            model.status = status.value
            model.started_at = started_at or model.started_at
            model.completed_at = completed_at or model.completed_at
            model.cancelled_at = cancelled_at or model.cancelled_at
            model.exit_code = exit_code
            model.failure_reason = failure_reason
            model.output_truncated = model.output_truncated or output_truncated
            await session.commit()

    async def update_command(
        self,
        command_id: UUID,
        *,
        status: ExecutionStatus,
        exit_code: int | None,
        duration_ms: int | None,
    ) -> None:
        async with self._database.session() as session:
            model = await session.get(ExecutionCommand, command_id)
            if model is not None:
                model.execution_status = status.value
                model.exit_code = exit_code
                model.duration_ms = duration_ms
                await session.commit()

    async def append_event(self, event: ExecutionEvent) -> None:
        async with self._database.session() as session:
            session.add(
                ExecutionLog(
                    job_id=event.job_id,
                    sequence_number=event.sequence_number,
                    event_type=event.event.value,
                    stream=event.stream.value,
                    redacted_content=event.content,
                    created_at=event.created_at,
                )
            )
            await session.commit()

    async def list_events(self, job_id: UUID, user_id: UUID) -> tuple[ExecutionEvent, ...]:
        async with self._database.session() as session:
            allowed = await session.scalar(
                select(ExecutionJob.id)
                .join(ExecutionPlan, ExecutionJob.plan_id == ExecutionPlan.id)
                .where(ExecutionJob.id == job_id, ExecutionPlan.user_id == user_id)
            )
            if allowed is None:
                return ()
            models = tuple(
                (
                    await session.scalars(
                        select(ExecutionLog)
                        .where(ExecutionLog.job_id == job_id)
                        .order_by(ExecutionLog.sequence_number)
                    )
                ).all()
            )
        return tuple(
            ExecutionEvent(
                job_id=model.job_id,
                sequence_number=model.sequence_number,
                event=ExecutionEventType(model.event_type),
                stream=ExecutionStream(model.stream)
                if model.stream in ExecutionStream._value2member_map_
                else ExecutionStream.SYSTEM,
                content=model.redacted_content,
                created_at=model.created_at,
            )
            for model in models
        )

    async def list_history(
        self, user_id: UUID, project_id: UUID | None, *, limit: int
    ) -> tuple[ExecutionJobRecord, ...]:
        statement = (
            select(ExecutionJob)
            .join(ExecutionPlan, ExecutionJob.plan_id == ExecutionPlan.id)
            .where(ExecutionPlan.user_id == user_id)
            .order_by(ExecutionJob.created_at.desc())
            .limit(limit)
        )
        if project_id is not None:
            statement = statement.where(ExecutionPlan.project_id == project_id)
        async with self._database.session() as session:
            return tuple(_job_record(model) for model in (await session.scalars(statement)).all())

    async def active_job_ids(self, user_id: UUID) -> tuple[UUID, ...]:
        async with self._database.session() as session:
            values = await session.scalars(
                select(ExecutionJob.id)
                .join(ExecutionPlan, ExecutionJob.plan_id == ExecutionPlan.id)
                .where(
                    ExecutionPlan.user_id == user_id,
                    ExecutionJob.status.in_(
                        [ExecutionStatus.QUEUED.value, ExecutionStatus.RUNNING.value]
                    ),
                )
            )
            return tuple(values.all())

    async def list_grants(
        self, user_id: UUID, project_id: UUID | None
    ) -> tuple[PermissionGrantRecord, ...]:
        statement = select(PermissionGrant).where(PermissionGrant.user_id == user_id)
        if project_id is not None:
            statement = statement.where(
                (PermissionGrant.project_id == project_id) | (PermissionGrant.project_id.is_(None))
            )
        async with self._database.session() as session:
            return tuple(_grant_record(model) for model in (await session.scalars(statement)).all())

    async def add_grant(self, grant: PermissionGrantRecord) -> PermissionGrantRecord:
        async with self._database.session() as session:
            session.add(
                PermissionGrant(
                    id=grant.id,
                    user_id=grant.user_id,
                    project_id=grant.project_id,
                    capability=grant.capability,
                    scope=grant.scope.value,
                    allowed_categories=[item.value for item in grant.allowed_categories],
                    allowed_directories=list(grant.allowed_directories),
                    network_allowed=grant.network_allowed,
                    modifications_allowed=grant.modifications_allowed,
                    expires_at=grant.expires_at,
                    maximum_uses=grant.maximum_uses,
                    use_count=grant.use_count,
                    revoked_at=grant.revoked_at,
                    created_at=grant.created_at,
                )
            )
            await session.commit()
        return grant

    async def consume_grant(self, grant_id: UUID, user_id: UUID) -> bool:
        now = datetime.now(UTC)
        async with self._database.session() as session:
            model = await session.scalar(
                select(PermissionGrant).where(
                    PermissionGrant.id == grant_id, PermissionGrant.user_id == user_id
                )
            )
            if model is None or model.revoked_at is not None:
                return False
            if model.expires_at is not None and model.expires_at <= now:
                return False
            if model.maximum_uses is not None and model.use_count >= model.maximum_uses:
                return False
            model.use_count += 1
            await session.commit()
            return True

    async def revoke_grant(self, grant_id: UUID, user_id: UUID, revoked_at: datetime) -> bool:
        async with self._database.session() as session:
            model = await session.scalar(
                select(PermissionGrant).where(
                    PermissionGrant.id == grant_id, PermissionGrant.user_id == user_id
                )
            )
            if model is None:
                return False
            model.revoked_at = revoked_at
            await session.commit()
            return True

    async def add_artifact(self, artifact: ExecutionArtifactRecord) -> ExecutionArtifactRecord:
        async with self._database.session() as session:
            session.add(
                ExecutionArtifact(
                    id=artifact.id,
                    job_id=artifact.job_id,
                    artifact_type=artifact.artifact_type,
                    relative_path=artifact.relative_path,
                    checksum=artifact.checksum,
                    size_bytes=artifact.size_bytes,
                    created_at=artifact.created_at,
                )
            )
            await session.commit()
        return artifact

    async def list_artifacts(
        self, job_id: UUID, user_id: UUID
    ) -> tuple[ExecutionArtifactRecord, ...]:
        async with self._database.session() as session:
            allowed = await session.scalar(
                select(ExecutionJob.id)
                .join(ExecutionPlan, ExecutionJob.plan_id == ExecutionPlan.id)
                .where(ExecutionJob.id == job_id, ExecutionPlan.user_id == user_id)
            )
            if allowed is None:
                return ()
            models = tuple(
                (
                    await session.scalars(
                        select(ExecutionArtifact).where(ExecutionArtifact.job_id == job_id)
                    )
                ).all()
            )
        return tuple(
            ExecutionArtifactRecord(
                id=model.id,
                job_id=model.job_id,
                artifact_type=model.artifact_type,
                relative_path=model.relative_path,
                checksum=model.checksum,
                size_bytes=model.size_bytes,
                created_at=model.created_at,
            )
            for model in models
        )
