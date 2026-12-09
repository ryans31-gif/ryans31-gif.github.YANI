"""HTTP contracts for specialist-agent orchestration."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from yani_backend.application.agents.schemas import (
    AgentCapability,
    AgentRole,
    ConflictStatus,
    OrchestrationMode,
    OrchestrationStatus,
    RiskLevel,
    TaskStatus,
)


class OrchestrationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID
    conversation_id: UUID | None = None
    title: str = Field(min_length=1, max_length=240)
    objective: str = Field(min_length=1, max_length=20_000)
    mode: OrchestrationMode = OrchestrationMode.PROPOSAL
    maximum_concurrent_agents: int = Field(default=3, ge=1, le=8)


class OrchestrationResponse(BaseModel):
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
    started_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None
    failure_reason: str | None


class AgentResponse(BaseModel):
    id: UUID
    name: str
    role: AgentRole
    description: str
    capabilities: list[AgentCapability]
    supported_task_types: list[str]
    model_name: str
    enabled: bool
    system_prompt_version: str
    maximum_context_tokens: int
    default_timeout_seconds: int
    review_responsibilities: list[AgentCapability]


class AgentPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool | None = None
    model_name: str | None = Field(default=None, min_length=1, max_length=160)


class TaskResponse(BaseModel):
    id: UUID
    orchestration_run_id: UUID
    parent_task_id: UUID | None
    title: str
    description: str
    required_capabilities: list[AgentCapability]
    assigned_agent_id: UUID | None
    expected_output: str
    dependencies: list[UUID]
    priority: int
    risk_level: RiskLevel
    status: TaskStatus
    retry_count: int
    maximum_retries: int
    timeout_seconds: int
    started_at: datetime | None
    completed_at: datetime | None


class ConflictResponse(BaseModel):
    id: UUID
    orchestration_run_id: UUID
    title: str
    description: str
    agents_involved: list[UUID]
    task_ids: list[UUID]
    severity: RiskLevel
    evidence: list[str]
    options: list[str]
    recommended_resolution: str
    user_decision_required: bool
    status: ConflictStatus
    resolution: str | None
    resolved_by_user_id: UUID | None
    resolved_at: datetime | None


class ConflictResolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resolution: str = Field(min_length=1, max_length=4000)


class OrchestrationChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feedback: str = Field(min_length=1, max_length=4000)


class TaskReassignRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_id: UUID


class EventResponse(BaseModel):
    sequence: int
    event_type: str
    data: dict[str, object]
    created_at: datetime


class FinalResultResponse(BaseModel):
    summary: str
    findings: list[str]
    recommendations: list[str]
    affected_files: list[str]
    required_tests: list[str]
    proposed_changes: list[dict[str, object]]
    proposal_ready: bool
