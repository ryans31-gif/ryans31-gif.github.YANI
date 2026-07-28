"""Typed specialist-agent and orchestration value objects."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4


class AgentRole(StrEnum):
    LEAD_ORCHESTRATOR = "lead_orchestrator"
    SOFTWARE_ARCHITECT = "software_architect"
    BACKEND_ENGINEER = "backend_engineer"
    FRONTEND_ENGINEER = "frontend_engineer"
    DATABASE_SPECIALIST = "database_specialist"
    TEST_ENGINEER = "test_engineer"
    DEVOPS_SPECIALIST = "devops_specialist"
    NETWORKING_SPECIALIST = "networking_specialist"
    AI_ENGINEER = "ai_engineer"
    SECURITY_REVIEWER = "security_reviewer"
    DOCUMENTATION_SPECIALIST = "documentation_specialist"


class AgentCapability(StrEnum):
    ARCHITECTURE_DESIGN = "architecture_design"
    BACKEND_DEVELOPMENT = "backend_development"
    FRONTEND_DEVELOPMENT = "frontend_development"
    DATABASE_DESIGN = "database_design"
    TESTING = "testing"
    DEVOPS = "devops"
    NETWORKING = "networking"
    MACHINE_LEARNING = "machine_learning"
    SECURITY_REVIEW = "security_review"
    DOCUMENTATION = "documentation"
    CODE_REVIEW = "code_review"
    PROJECT_PLANNING = "project_planning"


class OrchestrationMode(StrEnum):
    ADVISORY = "advisory"
    PROPOSAL = "proposal"
    APPROVED_BUILD = "approved_build"
    REVIEW = "review"
    LEARNING = "learning"


class OrchestrationStatus(StrEnum):
    PLANNED = "planned"
    WAITING_FOR_APPROVAL = "waiting_for_approval"
    RUNNING = "running"
    PAUSED = "paused"
    WAITING_FOR_USER = "waiting_for_user"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskStatus(StrEnum):
    PLANNED = "planned"
    READY = "ready"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    WAITING_FOR_REVIEW = "waiting_for_review"
    WAITING_FOR_USER = "waiting_for_user"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    SUPERSEDED = "superseded"


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ReviewOutcome(StrEnum):
    APPROVED = "approved"
    APPROVED_WITH_NOTES = "approved_with_notes"
    CHANGES_REQUESTED = "changes_requested"
    REJECTED = "rejected"
    USER_DECISION_REQUIRED = "user_decision_required"


class ConflictStatus(StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class AgentMessageType(StrEnum):
    REQUEST_INFORMATION = "request_information"
    PROVIDE_RESULT = "provide_result"
    REPORT_BLOCKER = "report_blocker"
    IDENTIFY_DEPENDENCY = "identify_dependency"
    PROPOSE_CHANGE = "propose_change"
    REQUEST_REVIEW = "request_review"
    APPROVE_RESULT = "approve_result"
    REJECT_RESULT = "reject_result"
    REQUEST_CHANGES = "request_changes"
    RAISE_CONFLICT = "raise_conflict"
    REQUEST_USER_DECISION = "request_user_decision"


@dataclass(frozen=True, slots=True)
class AgentDefinitionRecord:
    id: UUID
    name: str
    role: AgentRole
    description: str
    capabilities: tuple[AgentCapability, ...]
    supported_task_types: tuple[str, ...]
    model_configuration_id: UUID | None
    model_name: str
    enabled: bool
    system_prompt_version: str
    maximum_context_tokens: int
    default_timeout_seconds: int
    review_responsibilities: tuple[AgentCapability, ...]


@dataclass(frozen=True, slots=True)
class TaskSpec:
    task_id: UUID = field(default_factory=uuid4)
    parent_task_id: UUID | None = None
    title: str = ""
    description: str = ""
    required_capabilities: tuple[AgentCapability, ...] = ()
    assigned_agent_role: AgentRole | None = None
    expected_output: str = ""
    dependencies: tuple[UUID, ...] = ()
    priority: int = 50
    risk_level: RiskLevel = RiskLevel.LOW
    context_requirements: tuple[str, ...] = ()
    tool_requirements: tuple[str, ...] = ()
    review_requirements: tuple[AgentCapability, ...] = ()
    timeout_seconds: int = 300
    maximum_retries: int = 1
    optional: bool = False
    status: TaskStatus = TaskStatus.PLANNED


@dataclass(frozen=True, slots=True)
class AgentOutput:
    task_id: UUID
    agent_role: AgentRole
    summary: str
    findings: tuple[str, ...] = ()
    assumptions: tuple[str, ...] = ()
    recommendations: tuple[str, ...] = ()
    alternatives: tuple[str, ...] = ()
    tradeoffs: tuple[str, ...] = ()
    risks: tuple[str, ...] = ()
    proposed_changes: tuple[dict[str, Any], ...] = ()
    affected_files: tuple[str, ...] = ()
    required_tests: tuple[str, ...] = ()
    dependencies: tuple[str, ...] = ()
    confidence: float = 0.5
    unresolved_questions: tuple[str, ...] = ()
    status: TaskStatus = TaskStatus.COMPLETED
    model_name: str = "mock-agent-v1"


@dataclass(frozen=True, slots=True)
class AgentReviewRecord:
    result_id: UUID
    reviewer_agent_id: UUID
    outcome: ReviewOutcome
    comments: str
    requested_changes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class AgentConflictRecord:
    conflict_id: UUID
    title: str
    description: str
    agents_involved: tuple[UUID, ...]
    task_ids: tuple[UUID, ...]
    severity: RiskLevel
    evidence: tuple[str, ...]
    options: tuple[str, ...]
    recommended_resolution: str
    user_decision_required: bool
    status: ConflictStatus = ConflictStatus.OPEN


@dataclass(frozen=True, slots=True)
class AgentMessageRecord:
    orchestration_run_id: UUID
    source_agent_id: UUID
    target_agent_id: UUID | None
    task_id: UUID
    message_type: AgentMessageType
    structured_content: dict[str, Any]
    created_at: datetime | None = None
