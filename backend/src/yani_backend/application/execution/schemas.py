"""Framework-independent typed execution records."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class PermissionDecision(StrEnum):
    ALLOW = "allow"
    ASK = "ask"
    DENY = "deny"


class PermissionScope(StrEnum):
    COMMAND = "command"
    PLAN = "plan"
    SESSION = "session"
    PROJECT = "project"
    GLOBAL_LOW_RISK = "global_low_risk"


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"


class ExecutionStatus(StrEnum):
    PROPOSED = "proposed"
    APPROVAL_REQUIRED = "approval_required"
    APPROVED = "approved"
    REJECTED = "rejected"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"


class RunnerType(StrEnum):
    DOCKER = "docker"
    LOCAL = "local"
    MOCK = "mock"


class CommandCategory(StrEnum):
    TEST = "test"
    LINT = "lint"
    FORMAT = "format"
    TYPE_CHECK = "type_check"
    BUILD = "build"
    MIGRATION = "migration"
    DEPENDENCY_INSTALL = "dependency_install"
    DEVELOPMENT_SERVICE = "development_service"
    VERSION_CHECK = "version_check"
    READ_ONLY_INSPECTION = "read_only_inspection"
    PROJECT_SCRIPT = "project_script"
    CODE_GENERATION = "code_generation"
    UNKNOWN = "unknown"


class ExecutionStream(StrEnum):
    SYSTEM = "system"
    STDOUT = "stdout"
    STDERR = "stderr"


class ExecutionEventType(StrEnum):
    PLAN_CREATED = "plan_created"
    APPROVAL_REQUIRED = "approval_required"
    QUEUED = "queued"
    STARTED = "started"
    STDOUT = "stdout"
    STDERR = "stderr"
    PROGRESS = "progress"
    WARNING = "warning"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"
    FAILED = "failed"
    COMPLETED = "completed"
    ARTIFACT_CREATED = "artifact_created"


@dataclass(frozen=True, slots=True)
class ResourceLimits:
    cpu_count: float = 1.0
    memory_mb: int = 512
    process_count: int = 128
    output_bytes: int = 1_000_000


@dataclass(frozen=True, slots=True)
class NetworkRequirement:
    required: bool = False
    reason: str | None = None
    allowed_hosts: tuple[str, ...] = ()
    credentials_required: bool = False


@dataclass(frozen=True, slots=True)
class ExecutionCommandSpec:
    id: UUID
    executable: str
    arguments: tuple[str, ...]
    working_directory: str
    environment_variable_names: tuple[str, ...]
    expected_output: str
    expected_changes: tuple[str, ...]
    timeout_seconds: int
    network: NetworkRequirement
    risk_level: RiskLevel
    category: CommandCategory
    execution_order: int
    stop_plan_on_failure: bool
    approval_status: ApprovalStatus = ApprovalStatus.PENDING
    execution_status: ExecutionStatus = ExecutionStatus.PROPOSED
    exit_code: int | None = None
    duration_ms: int | None = None


@dataclass(frozen=True, slots=True)
class ExecutionPlanSpec:
    id: UUID
    user_id: UUID
    project_id: UUID
    conversation_id: UUID | None
    title: str
    purpose: str
    commands: tuple[ExecutionCommandSpec, ...]
    risk_level: RiskLevel
    expected_changes: tuple[str, ...]
    network: NetworkRequirement
    environment_requirements: tuple[str, ...]
    timeout_seconds: int
    resource_limits: ResourceLimits
    approval_status: ApprovalStatus
    status: ExecutionStatus
    created_at: datetime
    expires_at: datetime
    updated_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class ExecutionJobRecord:
    id: UUID
    plan_id: UUID
    runner_type: RunnerType
    status: ExecutionStatus
    queued_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None
    exit_code: int | None = None
    failure_reason: str | None = None
    output_truncated: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class ExecutionEvent:
    job_id: UUID
    sequence_number: int
    event: ExecutionEventType
    stream: ExecutionStream
    content: str
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class PermissionGrantRecord:
    id: UUID
    user_id: UUID
    project_id: UUID | None
    capability: str
    scope: PermissionScope
    allowed_categories: tuple[CommandCategory, ...]
    allowed_directories: tuple[str, ...]
    network_allowed: bool
    modifications_allowed: bool
    expires_at: datetime | None
    maximum_uses: int | None
    use_count: int
    revoked_at: datetime | None
    created_at: datetime

    def is_available(self, *, now: datetime) -> bool:
        if self.revoked_at is not None:
            return False
        if self.expires_at is not None and self.expires_at <= now:
            return False
        return self.maximum_uses is None or self.use_count < self.maximum_uses


@dataclass(frozen=True, slots=True)
class ExecutionArtifactRecord:
    id: UUID
    job_id: UUID
    artifact_type: str
    relative_path: str
    checksum: str
    size_bytes: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class RunnerResult:
    exit_code: int | None
    status: ExecutionStatus
    duration_ms: int
    output_truncated: bool
    failure_reason: str | None = None
