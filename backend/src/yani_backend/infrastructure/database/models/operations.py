"""Operational deployment, release, backup, and incident records."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from yani_backend.infrastructure.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class DeploymentEnvironment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "deployment_environments"
    __table_args__ = (Index("ix_deployment_environments_type", "environment_type"),)

    name: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    environment_type: Mapped[str] = mapped_column(String(30), nullable=False)
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    region: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    configuration_reference: Mapped[str | None] = mapped_column(String(240), nullable=True)


class Release(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "releases"

    version: Mapped[str] = mapped_column(String(80), nullable=False)
    source_commit: Mapped[str] = mapped_column(String(80), nullable=False)
    container_images: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)
    release_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    migration_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    checksums: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    created_by_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DeploymentPlan(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "deployment_plans"
    __table_args__ = (
        Index("ix_deployment_plans_environment_status", "environment_id", "approval_status"),
    )

    environment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("deployment_environments.id", ondelete="RESTRICT"),
        nullable=False,
    )
    release_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("releases.id", ondelete="RESTRICT"), nullable=False
    )
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    services_affected: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    configuration_changes: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    secret_references: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    migrations: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    infrastructure_changes: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    expected_downtime_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    risk_level: Mapped[str] = mapped_column(String(20), nullable=False)
    strategy: Mapped[str] = mapped_column(String(30), nullable=False)
    rollback_plan: Mapped[str] = mapped_column(Text, nullable=False)
    backup_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    approval_status: Mapped[str] = mapped_column(String(30), nullable=False)
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )


class DeploymentRun(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "deployment_runs"

    deployment_plan_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("deployment_plans.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    previous_release_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    resulting_release_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    health_check_status: Mapped[str] = mapped_column(String(30), nullable=False)
    rollback_run_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    events: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DeploymentApproval(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "deployment_approvals"

    deployment_plan_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("deployment_plans.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    decision: Mapped[str] = mapped_column(String(30), nullable=False)
    comments: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class BackupRecord(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "backup_records"

    environment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("deployment_environments.id", ondelete="RESTRICT"),
        nullable=False,
    )
    backup_type: Mapped[str] = mapped_column(String(50), nullable=False)
    storage_reference: Mapped[str] = mapped_column(String(500), nullable=False)
    checksum: Mapped[str] = mapped_column(String(128), nullable=False)
    encrypted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    kms_key_reference: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_release_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    migration_revision: Mapped[str | None] = mapped_column(String(80), nullable=True)
    retention_days: Mapped[int] = mapped_column(Integer, nullable=False, default=30)


class Incident(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "incidents"

    environment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("deployment_environments.id", ondelete="RESTRICT"),
        nullable=False,
    )
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    root_cause: Mapped[str | None] = mapped_column(Text, nullable=True)
    corrective_actions: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
