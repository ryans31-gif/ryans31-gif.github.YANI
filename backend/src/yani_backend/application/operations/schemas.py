"""Typed deployment and operations contracts."""

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class EnvironmentType(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class DeploymentStatus(StrEnum):
    PLANNED = "planned"
    APPROVAL_REQUIRED = "approval_required"
    APPROVED = "approved"
    SCHEDULED = "scheduled"
    RUNNING = "running"
    HEALTH_CHECKING = "health_checking"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    ROLLED_BACK = "rolled_back"


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class BackupStatus(StrEnum):
    CREATED = "created"
    VERIFIED = "verified"
    FAILED = "failed"
    RESTORE_TESTED = "restore_tested"


class IncidentStatus(StrEnum):
    OPEN = "open"
    INVESTIGATING = "investigating"
    RESOLVED = "resolved"


class EnvironmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    environment_type: EnvironmentType
    provider: str
    region: str | None = None
    status: str
    configuration_reference: str | None = None


class Release(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    version: str = Field(min_length=1, max_length=80)
    source_commit: str = Field(min_length=7, max_length=80)
    container_images: dict[str, str] = Field(default_factory=dict)
    release_notes: str = ""
    migration_summary: str = ""
    checksums: dict[str, str] = Field(default_factory=dict)
    status: str = "candidate"
    created_by_user_id: UUID
    created_at: datetime | None = None


class DeploymentPlan(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    environment_id: UUID
    release_id: UUID
    purpose: str = Field(min_length=1, max_length=500)
    services_affected: list[str] = Field(default_factory=list)
    configuration_changes: list[str] = Field(default_factory=list)
    secret_references: list[str] = Field(default_factory=list)
    migrations: list[str] = Field(default_factory=list)
    infrastructure_changes: list[str] = Field(default_factory=list)
    expected_downtime_seconds: int = Field(default=0, ge=0)
    risk_level: RiskLevel = RiskLevel.MEDIUM
    strategy: str = "rolling"
    rollback_plan: str = Field(min_length=1)
    backup_required: bool = True
    approval_status: ApprovalStatus = ApprovalStatus.PENDING
    scheduled_for: datetime | None = None
    created_by_user_id: UUID
    created_at: datetime | None = None
    updated_at: datetime | None = None


class DeploymentRun(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    deployment_plan_id: UUID
    status: DeploymentStatus = DeploymentStatus.PLANNED
    started_at: datetime | None = None
    completed_at: datetime | None = None
    failure_reason: str | None = None
    previous_release_id: UUID | None = None
    resulting_release_id: UUID | None = None
    health_check_status: str = "pending"
    rollback_run_id: UUID | None = None
    events: list[dict[str, Any]] = Field(default_factory=list)


class BackupRecordResponse(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    environment_id: UUID
    backup_type: str
    storage_reference: str
    checksum: str
    encrypted: bool
    status: BackupStatus
    started_at: datetime | None = None
    completed_at: datetime | None = None
    verified_at: datetime | None = None
    expires_at: datetime | None = None
    failure_reason: str | None = None
    kms_key_reference: str | None = None
    source_release_id: UUID | None = None
    migration_revision: str | None = None
    retention_days: int = Field(default=30, ge=1, le=3650)


class IncidentResponse(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    environment_id: UUID
    severity: str
    title: str
    description: str
    status: IncidentStatus = IncidentStatus.OPEN
    detected_at: datetime | None = None
    resolved_at: datetime | None = None
    root_cause: str | None = None
    corrective_actions: list[str] = Field(default_factory=list)
