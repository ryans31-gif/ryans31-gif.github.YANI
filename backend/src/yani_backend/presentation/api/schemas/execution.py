"""Controlled execution HTTP contracts."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from yani_backend.application.execution.schemas import (
    ApprovalStatus,
    CommandCategory,
    ExecutionStatus,
    PermissionScope,
    RiskLevel,
    RunnerType,
)


class NetworkRequirementRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    required: bool = False
    reason: str | None = Field(default=None, max_length=500)
    allowed_hosts: list[str] = Field(default_factory=list, max_length=20)
    credentials_required: bool = False


class ResourceLimitsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cpu_count: float = Field(default=1.0, gt=0, le=8)
    memory_mb: int = Field(default=512, ge=64, le=8192)
    process_count: int = Field(default=128, ge=16, le=1024)
    output_bytes: int = Field(default=1_000_000, ge=1024, le=10_000_000)


class ExecutionCommandRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    executable: str = Field(min_length=1, max_length=100)
    arguments: list[str] = Field(default_factory=list, max_length=100)
    working_directory: str = Field(default=".", min_length=1, max_length=1000)
    environment_variable_names: list[str] = Field(default_factory=list, max_length=50)
    expected_output: str = Field(
        default="Command completes with a clear exit status", max_length=1000
    )
    expected_changes: list[str] = Field(default_factory=list, max_length=100)
    timeout_seconds: int = Field(default=300, ge=1, le=7200)
    network: NetworkRequirementRequest = Field(default_factory=NetworkRequirementRequest)
    execution_order: int = Field(default=0, ge=0, le=100)
    stop_plan_on_failure: bool = True


class ExecutionPlanCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID
    conversation_id: UUID | None = None
    title: str = Field(min_length=1, max_length=240)
    purpose: str = Field(min_length=1, max_length=2000)
    commands: list[ExecutionCommandRequest] = Field(min_length=1, max_length=25)
    resource_limits: ResourceLimitsRequest = Field(default_factory=ResourceLimitsRequest)
    runner_type: RunnerType = RunnerType.DOCKER


class ExecutionPlanModify(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=240)
    purpose: str = Field(min_length=1, max_length=2000)
    commands: list[ExecutionCommandRequest] = Field(min_length=1, max_length=25)
    runner_type: RunnerType = RunnerType.DOCKER


class NetworkRequirementResponse(BaseModel):
    required: bool
    reason: str | None
    allowed_hosts: list[str]
    credentials_required: bool


class ResourceLimitsResponse(BaseModel):
    cpu_count: float
    memory_mb: int
    process_count: int
    output_bytes: int


class ExecutionCommandResponse(BaseModel):
    id: UUID
    executable: str
    arguments: list[str]
    working_directory: str
    environment_variable_names: list[str]
    expected_output: str
    expected_changes: list[str]
    timeout_seconds: int
    network: NetworkRequirementResponse
    risk_level: RiskLevel
    category: CommandCategory
    execution_order: int
    stop_plan_on_failure: bool
    approval_status: ApprovalStatus
    execution_status: ExecutionStatus
    exit_code: int | None
    duration_ms: int | None


class ExecutionPlanResponse(BaseModel):
    id: UUID
    project_id: UUID
    conversation_id: UUID | None
    title: str
    purpose: str
    commands: list[ExecutionCommandResponse]
    risk_level: RiskLevel
    expected_changes: list[str]
    network: NetworkRequirementResponse
    environment_requirements: list[str]
    timeout_seconds: int
    resource_limits: ResourceLimitsResponse
    approval_status: ApprovalStatus
    status: ExecutionStatus
    created_at: datetime
    expires_at: datetime
    updated_at: datetime | None


class ExecutionJobCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_id: UUID
    runner_type: RunnerType | None = None


class ExecutionJobResponse(BaseModel):
    id: UUID
    plan_id: UUID
    runner_type: RunnerType
    status: ExecutionStatus
    queued_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None
    exit_code: int | None
    failure_reason: str | None
    output_truncated: bool
    created_at: datetime
    updated_at: datetime | None


class RunnerCapabilityResponse(BaseModel):
    available: bool
    runner_type: RunnerType
    detail: str
    reduced_isolation: bool


class StopAllResponse(BaseModel):
    cancelled_jobs: int


class CancellationResponse(BaseModel):
    cancellation_requested: bool


class PermissionGrantCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID | None = None
    capability: str = Field(default="execute", min_length=1, max_length=100)
    scope: PermissionScope
    allowed_categories: list[CommandCategory] = Field(default_factory=list)
    allowed_directories: list[str] = Field(default_factory=list, max_length=100)
    network_allowed: bool = False
    modifications_allowed: bool = False
    expires_at: datetime | None = None
    maximum_uses: int | None = Field(default=None, ge=1, le=1000)
