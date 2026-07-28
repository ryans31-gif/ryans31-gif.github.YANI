"""Application records returned by orchestration use cases."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from yani_backend.application.agents.schemas import (
    AgentConflictRecord,
    AgentOutput,
    OrchestrationMode,
    OrchestrationStatus,
    TaskSpec,
)


@dataclass(frozen=True, slots=True)
class OrchestrationRecord:
    id: UUID
    user_id: UUID
    project_id: UUID
    conversation_id: UUID | None
    title: str
    objective: str
    mode: OrchestrationMode
    status: OrchestrationStatus
    lead_agent_id: UUID | None
    maximum_concurrent_agents: int
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None
    failure_reason: str | None = None


@dataclass(frozen=True, slots=True)
class TaskRecord:
    spec: TaskSpec
    orchestration_run_id: UUID
    assigned_agent_id: UUID | None
    context_reference: dict[str, Any] = field(default_factory=dict)
    retry_count: int = 0
    started_at: datetime | None = None
    completed_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class ResultRecord:
    id: UUID
    task_id: UUID
    agent_id: UUID
    output: AgentOutput
    validation_errors: tuple[str, ...] = ()
    created_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class ConflictRecord:
    id: UUID
    orchestration_run_id: UUID
    conflict: AgentConflictRecord
    resolution: str | None = None
    resolved_by_user_id: UUID | None = None
    resolved_at: datetime | None = None
