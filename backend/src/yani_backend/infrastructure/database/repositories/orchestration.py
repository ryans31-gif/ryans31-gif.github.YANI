"""SQLAlchemy persistence adapter for agent orchestration."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select

from yani_backend.application.agents.schemas import (
    AgentCapability,
    AgentConflictRecord,
    AgentDefinitionRecord,
    AgentOutput,
    AgentRole,
    ConflictStatus,
    OrchestrationMode,
    OrchestrationStatus,
    RiskLevel,
    TaskSpec,
    TaskStatus,
)
from yani_backend.application.orchestration.event_stream import OrchestrationEvent
from yani_backend.application.orchestration.schemas import (
    ConflictRecord,
    OrchestrationRecord,
    ResultRecord,
    TaskRecord,
)
from yani_backend.infrastructure.database import Database
from yani_backend.infrastructure.database.models import (
    AgentConflict,
    AgentDefinition,
    AgentMessage,
    AgentResult,
    AgentReview,
    AgentTask,
    AgentTaskDependency,
    FileTaskOwnership,
    OrchestrationRun,
)
from yani_backend.infrastructure.database.models import (
    OrchestrationEvent as OrchestrationEventModel,
)


def _run(model: OrchestrationRun) -> OrchestrationRecord:
    return OrchestrationRecord(
        model.id,
        model.user_id,
        model.project_id,
        model.conversation_id,
        model.title,
        model.objective,
        OrchestrationMode(model.mode),
        OrchestrationStatus(model.status),
        model.lead_agent_id,
        model.maximum_concurrent_agents,
        model.created_at,
        model.updated_at,
        model.started_at,
        model.completed_at,
        model.cancelled_at,
        model.failure_reason,
    )


def _task(model: AgentTask, dependencies: tuple[UUID, ...] = ()) -> TaskRecord:
    spec = TaskSpec(
        task_id=model.id,
        parent_task_id=model.parent_task_id,
        title=model.title,
        description=model.description,
        required_capabilities=tuple(
            AgentCapability(value) for value in model.required_capabilities
        ),
        expected_output=model.expected_output,
        dependencies=dependencies,
        priority=model.priority,
        risk_level=RiskLevel(model.risk_level),
        timeout_seconds=model.timeout_seconds,
        maximum_retries=model.maximum_retries,
        status=TaskStatus(model.status),
    )
    return TaskRecord(
        spec,
        model.orchestration_run_id,
        model.assigned_agent_id,
        dict(model.context_reference or {}),
        model.retry_count,
        model.started_at,
        model.completed_at,
    )


class SQLAlchemyOrchestrationRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def seed_agents(self, definitions: tuple[AgentDefinitionRecord, ...]) -> None:
        if not hasattr(self._database, "session"):
            # Health/unit-test database doubles intentionally expose only ping/dispose.
            return
        async with self._database.session() as session:
            for definition in definitions:
                existing = await session.scalar(
                    select(AgentDefinition).where(AgentDefinition.id == definition.id)
                )
                values = {
                    "name": definition.name,
                    "role": definition.role.value,
                    "description": definition.description,
                    "capabilities": [item.value for item in definition.capabilities],
                    "supported_task_types": list(definition.supported_task_types),
                    "default_model_configuration_id": definition.model_configuration_id,
                    "model_name": definition.model_name,
                    "enabled": definition.enabled,
                    "system_prompt_version": definition.system_prompt_version,
                    "maximum_context_tokens": definition.maximum_context_tokens,
                    "default_timeout_seconds": definition.default_timeout_seconds,
                    "review_responsibilities": [
                        item.value for item in definition.review_responsibilities
                    ],
                }
                if existing is None:
                    session.add(AgentDefinition(id=definition.id, **values))
                else:
                    for key, value in values.items():
                        setattr(existing, key, value)
            await session.commit()

    async def list_agents(self) -> tuple[AgentDefinitionRecord, ...]:
        async with self._database.session() as session:
            models = (
                await session.scalars(select(AgentDefinition).order_by(AgentDefinition.name))
            ).all()
            return tuple(
                AgentDefinitionRecord(
                    model.id,
                    model.name,
                    AgentRole(model.role),
                    model.description,
                    tuple(AgentCapability(item) for item in model.capabilities),
                    tuple(model.supported_task_types),
                    model.default_model_configuration_id,
                    model.model_name,
                    model.enabled,
                    model.system_prompt_version,
                    model.maximum_context_tokens,
                    model.default_timeout_seconds,
                    tuple(AgentCapability(item) for item in model.review_responsibilities),
                )
                for model in models
            )

    async def update_agent(
        self, agent_id: UUID, *, enabled: bool | None = None, model_name: str | None = None
    ) -> AgentDefinitionRecord | None:
        """Persist the safe, user-configurable parts of an agent definition."""
        async with self._database.session() as session:
            model = await session.scalar(
                select(AgentDefinition).where(AgentDefinition.id == agent_id)
            )
            if model is None:
                return None
            if enabled is not None:
                model.enabled = enabled
            if model_name is not None:
                model.model_name = model_name
            await session.commit()
            await session.refresh(model)
            return AgentDefinitionRecord(
                model.id,
                model.name,
                AgentRole(model.role),
                model.description,
                tuple(AgentCapability(item) for item in model.capabilities),
                tuple(model.supported_task_types),
                model.default_model_configuration_id,
                model.model_name,
                model.enabled,
                model.system_prompt_version,
                model.maximum_context_tokens,
                model.default_timeout_seconds,
                tuple(AgentCapability(item) for item in model.review_responsibilities),
            )

    async def update_task_assignment(
        self, task_id: UUID, user_id: UUID, agent_id: UUID
    ) -> TaskRecord | None:
        async with self._database.session() as session:
            model = await session.scalar(
                select(AgentTask)
                .join(OrchestrationRun, OrchestrationRun.id == AgentTask.orchestration_run_id)
                .where(AgentTask.id == task_id, OrchestrationRun.user_id == user_id)
            )
            if model is None:
                return None
            model.assigned_agent_id = agent_id
            model.updated_at = datetime.now(UTC)
            await session.commit()
            await session.refresh(model)
            dependencies = (
                await session.scalars(
                    select(AgentTaskDependency.depends_on_task_id).where(
                        AgentTaskDependency.task_id == task_id
                    )
                )
            ).all()
            return _task(model, tuple(dependencies))

    async def create_run(
        self,
        *,
        user_id: UUID,
        project_id: UUID,
        conversation_id: UUID | None,
        title: str,
        objective: str,
        mode: OrchestrationMode,
        maximum_concurrent_agents: int,
        lead_agent_id: UUID | None,
    ) -> OrchestrationRecord:
        async with self._database.session() as session:
            model = OrchestrationRun(
                user_id=user_id,
                project_id=project_id,
                conversation_id=conversation_id,
                title=title,
                objective=objective,
                mode=mode.value,
                status=OrchestrationStatus.WAITING_FOR_APPROVAL.value
                if mode is not OrchestrationMode.ADVISORY
                else OrchestrationStatus.PLANNED.value,
                maximum_concurrent_agents=maximum_concurrent_agents,
                lead_agent_id=lead_agent_id,
            )
            session.add(model)
            await session.commit()
            await session.refresh(model)
            return _run(model)

    async def get_run(self, run_id: UUID, user_id: UUID) -> OrchestrationRecord | None:
        async with self._database.session() as session:
            model = await session.scalar(
                select(OrchestrationRun).where(
                    OrchestrationRun.id == run_id, OrchestrationRun.user_id == user_id
                )
            )
            return _run(model) if model is not None else None

    async def list_runs(
        self, user_id: UUID, project_id: UUID | None = None
    ) -> tuple[OrchestrationRecord, ...]:
        async with self._database.session() as session:
            query = select(OrchestrationRun).where(OrchestrationRun.user_id == user_id)
            if project_id is not None:
                query = query.where(OrchestrationRun.project_id == project_id)
            models = (
                await session.scalars(query.order_by(OrchestrationRun.created_at.desc()))
            ).all()
            return tuple(_run(model) for model in models)

    async def update_run(
        self, run_id: UUID, user_id: UUID, **changes: object
    ) -> OrchestrationRecord | None:
        async with self._database.session() as session:
            model = await session.scalar(
                select(OrchestrationRun).where(
                    OrchestrationRun.id == run_id, OrchestrationRun.user_id == user_id
                )
            )
            if model is None:
                return None
            for key, value in changes.items():
                setattr(
                    model, key, value.value if isinstance(value, (OrchestrationStatus,)) else value
                )
            model.updated_at = datetime.now(UTC)
            await session.commit()
            await session.refresh(model)
            return _run(model)

    async def save_tasks(
        self, run_id: UUID, tasks: tuple[TaskSpec, ...], assignments: dict[UUID, UUID]
    ) -> tuple[TaskRecord, ...]:
        async with self._database.session() as session:
            models: list[AgentTask] = []
            for task in tasks:
                models.append(
                    AgentTask(
                        id=task.task_id,
                        orchestration_run_id=run_id,
                        assigned_agent_id=assignments.get(task.task_id),
                        parent_task_id=task.parent_task_id,
                        title=task.title,
                        description=task.description,
                        required_capabilities=[item.value for item in task.required_capabilities],
                        expected_output=task.expected_output,
                        priority=task.priority,
                        risk_level=task.risk_level.value,
                        status=task.status.value,
                        context_reference={},
                        retry_count=0,
                        maximum_retries=task.maximum_retries,
                        timeout_seconds=task.timeout_seconds,
                    )
                )
                for dependency in task.dependencies:
                    session.add(
                        AgentTaskDependency(
                            id=uuid4(),
                            task_id=task.task_id,
                            depends_on_task_id=dependency,
                            dependency_type="finish_to_start",
                            required=True,
                            created_at=datetime.now(UTC),
                        )
                    )
            session.add_all(models)
            await session.commit()
            return tuple(
                _task(model, task.dependencies) for model, task in zip(models, tasks, strict=True)
            )

    async def list_tasks(self, run_id: UUID, user_id: UUID) -> tuple[TaskRecord, ...]:
        async with self._database.session() as session:
            allowed = await session.scalar(
                select(OrchestrationRun.id).where(
                    OrchestrationRun.id == run_id, OrchestrationRun.user_id == user_id
                )
            )
            if allowed is None:
                return ()
            models = (
                await session.scalars(
                    select(AgentTask)
                    .where(AgentTask.orchestration_run_id == run_id)
                    .order_by(AgentTask.priority, AgentTask.created_at)
                )
            ).all()
            dependencies = (
                await session.execute(
                    select(
                        AgentTaskDependency.task_id, AgentTaskDependency.depends_on_task_id
                    ).where(AgentTaskDependency.task_id.in_([item.id for item in models]))
                )
            ).all()
            grouped: dict[UUID, list[UUID]] = {}
            for task_id, dependency in dependencies:
                grouped.setdefault(task_id, []).append(dependency)
            return tuple(_task(model, tuple(grouped.get(model.id, []))) for model in models)

    async def update_task(
        self, task_id: UUID, user_id: UUID, status: TaskStatus, *, retry_count: int | None = None
    ) -> TaskRecord | None:
        async with self._database.session() as session:
            model = await session.scalar(
                select(AgentTask)
                .join(OrchestrationRun, OrchestrationRun.id == AgentTask.orchestration_run_id)
                .where(AgentTask.id == task_id, OrchestrationRun.user_id == user_id)
            )
            if model is None:
                return None
            model.status = status.value
            if retry_count is not None:
                model.retry_count = retry_count
            if status is TaskStatus.IN_PROGRESS:
                model.started_at = datetime.now(UTC)
            if status in {TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED}:
                model.completed_at = datetime.now(UTC)
            await session.commit()
            await session.refresh(model)
            return _task(model)

    async def save_result(self, result: ResultRecord) -> None:
        async with self._database.session() as session:
            output = result.output
            session.add(
                AgentResult(
                    id=result.id,
                    task_id=result.task_id,
                    agent_id=result.agent_id,
                    model_configuration_id=None,
                    summary=output.summary,
                    structured_output={
                        "task_id": str(output.task_id),
                        "agent_role": output.agent_role.value,
                        "summary": output.summary,
                        "findings": list(output.findings),
                        "assumptions": list(output.assumptions),
                        "recommendations": list(output.recommendations),
                        "alternatives": list(output.alternatives),
                        "tradeoffs": list(output.tradeoffs),
                        "risks": list(output.risks),
                        "proposed_changes": list(output.proposed_changes),
                        "affected_files": list(output.affected_files),
                        "required_tests": list(output.required_tests),
                        "dependencies": list(output.dependencies),
                        "confidence": output.confidence,
                        "unresolved_questions": list(output.unresolved_questions),
                        "status": output.status.value,
                        "model_name": output.model_name,
                    },
                    confidence=output.confidence,
                    status=output.status.value,
                    validation_errors=list(result.validation_errors),
                )
            )
            await session.commit()

    async def list_results(self, run_id: UUID, user_id: UUID) -> tuple[ResultRecord, ...]:
        async with self._database.session() as session:
            allowed = await session.scalar(
                select(OrchestrationRun.id).where(
                    OrchestrationRun.id == run_id, OrchestrationRun.user_id == user_id
                )
            )
            if allowed is None:
                return ()
            rows = (
                await session.scalars(
                    select(AgentResult)
                    .join(AgentTask, AgentTask.id == AgentResult.task_id)
                    .where(AgentTask.orchestration_run_id == run_id)
                    .order_by(AgentResult.created_at)
                )
            ).all()
            results: list[ResultRecord] = []
            for row in rows:
                value = dict(row.structured_output)
                output = AgentOutput(
                    task_id=UUID(str(value["task_id"])),
                    agent_role=AgentRole(str(value["agent_role"])),
                    summary=str(value["summary"]),
                    findings=tuple(value.get("findings", [])),
                    assumptions=tuple(value.get("assumptions", [])),
                    recommendations=tuple(value.get("recommendations", [])),
                    alternatives=tuple(value.get("alternatives", [])),
                    tradeoffs=tuple(value.get("tradeoffs", [])),
                    risks=tuple(value.get("risks", [])),
                    proposed_changes=tuple(value.get("proposed_changes", [])),
                    affected_files=tuple(value.get("affected_files", [])),
                    required_tests=tuple(value.get("required_tests", [])),
                    dependencies=tuple(value.get("dependencies", [])),
                    confidence=float(value.get("confidence", row.confidence)),
                    unresolved_questions=tuple(value.get("unresolved_questions", [])),
                    status=TaskStatus(str(value.get("status", row.status))),
                    model_name=str(value.get("model_name", "unknown")),
                )
                results.append(
                    ResultRecord(
                        row.id,
                        row.task_id,
                        row.agent_id,
                        output,
                        tuple(row.validation_errors),
                        row.created_at,
                    )
                )
            return tuple(results)

    async def save_review(self, review: dict[str, Any]) -> None:
        async with self._database.session() as session:
            session.add(AgentReview(**review))
            await session.commit()

    async def save_conflict(self, run_id: UUID, conflict: AgentConflictRecord) -> ConflictRecord:
        async with self._database.session() as session:
            model = AgentConflict(
                id=conflict.conflict_id,
                orchestration_run_id=run_id,
                title=conflict.title,
                description=conflict.description,
                agents_involved=[str(item) for item in conflict.agents_involved],
                task_ids=[str(item) for item in conflict.task_ids],
                severity=conflict.severity.value,
                evidence=list(conflict.evidence),
                options=list(conflict.options),
                recommended_resolution=conflict.recommended_resolution,
                user_decision_required=conflict.user_decision_required,
                status=conflict.status.value,
            )
            session.add(model)
            await session.commit()
            return ConflictRecord(model.id, run_id, conflict)

    async def list_conflicts(self, run_id: UUID, user_id: UUID) -> tuple[ConflictRecord, ...]:
        async with self._database.session() as session:
            allowed = await session.scalar(
                select(OrchestrationRun.id).where(
                    OrchestrationRun.id == run_id, OrchestrationRun.user_id == user_id
                )
            )
            if allowed is None:
                return ()
            models = (
                await session.scalars(
                    select(AgentConflict).where(AgentConflict.orchestration_run_id == run_id)
                )
            ).all()
            return tuple(
                ConflictRecord(
                    model.id,
                    run_id,
                    AgentConflictRecord(
                        model.id,
                        model.title,
                        model.description,
                        tuple(UUID(item) for item in model.agents_involved),
                        tuple(UUID(item) for item in model.task_ids),
                        RiskLevel(model.severity),
                        tuple(model.evidence),
                        tuple(model.options),
                        model.recommended_resolution,
                        model.user_decision_required,
                        ConflictStatus(model.status),
                    ),
                    model.resolution,
                    model.resolved_by_user_id,
                    model.resolved_at,
                )
                for model in models
            )

    async def resolve_conflict(
        self, conflict_id: UUID, user_id: UUID, resolution: str
    ) -> ConflictRecord | None:
        async with self._database.session() as session:
            model = await session.scalar(
                select(AgentConflict)
                .join(OrchestrationRun, OrchestrationRun.id == AgentConflict.orchestration_run_id)
                .where(AgentConflict.id == conflict_id, OrchestrationRun.user_id == user_id)
            )
            if model is None:
                return None
            model.status = ConflictStatus.RESOLVED.value
            model.resolution = resolution
            model.resolved_by_user_id = user_id
            model.resolved_at = datetime.now(UTC)
            await session.commit()
            return ConflictRecord(
                model.id,
                model.orchestration_run_id,
                AgentConflictRecord(
                    model.id,
                    model.title,
                    model.description,
                    tuple(UUID(item) for item in model.agents_involved),
                    tuple(UUID(item) for item in model.task_ids),
                    RiskLevel(model.severity),
                    tuple(model.evidence),
                    tuple(model.options),
                    model.recommended_resolution,
                    model.user_decision_required,
                    ConflictStatus(model.status),
                ),
                resolution,
                user_id,
                model.resolved_at,
            )

    async def save_message(self, message: dict[str, Any]) -> None:
        async with self._database.session() as session:
            session.add(AgentMessage(**message))
            await session.commit()

    async def save_event(self, run_id: UUID, event: OrchestrationEvent) -> None:
        async with self._database.session() as session:
            session.add(
                OrchestrationEventModel(
                    orchestration_run_id=run_id,
                    sequence=event.sequence,
                    event_type=event.event_type,
                    data=event.data,
                    created_at=event.created_at,
                )
            )
            await session.commit()

    async def next_event_sequence(self, run_id: UUID) -> int:
        async with self._database.session() as session:
            value = await session.scalar(
                select(func.max(OrchestrationEventModel.sequence)).where(
                    OrchestrationEventModel.orchestration_run_id == run_id
                )
            )
            return int(value or 0) + 1

    async def list_events(
        self, run_id: UUID, user_id: UUID, *, after_sequence: int = 0
    ) -> tuple[OrchestrationEvent, ...]:
        async with self._database.session() as session:
            allowed = await session.scalar(
                select(OrchestrationRun.id).where(
                    OrchestrationRun.id == run_id, OrchestrationRun.user_id == user_id
                )
            )
            if allowed is None:
                return ()
            models = (
                await session.scalars(
                    select(OrchestrationEventModel)
                    .where(
                        OrchestrationEventModel.orchestration_run_id == run_id,
                        OrchestrationEventModel.sequence > after_sequence,
                    )
                    .order_by(OrchestrationEventModel.sequence)
                )
            ).all()
            return tuple(
                OrchestrationEvent(item.sequence, item.event_type, dict(item.data), item.created_at)
                for item in models
            )

    async def save_ownership(
        self, run_id: UUID, task_id: UUID, relative_path: str, ownership_type: str = "primary"
    ) -> None:
        async with self._database.session() as session:
            session.add(
                FileTaskOwnership(
                    orchestration_run_id=run_id,
                    task_id=task_id,
                    relative_path=relative_path,
                    ownership_type=ownership_type,
                    status="active",
                    acquired_at=datetime.now(UTC),
                )
            )
            await session.commit()

    async def release_ownership(self, run_id: UUID, task_id: UUID) -> None:
        async with self._database.session() as session:
            models = (
                await session.scalars(
                    select(FileTaskOwnership).where(
                        FileTaskOwnership.orchestration_run_id == run_id,
                        FileTaskOwnership.task_id == task_id,
                        FileTaskOwnership.status == "active",
                    )
                )
            ).all()
            for model in models:
                model.status = "released"
                model.released_at = datetime.now(UTC)
            await session.commit()
