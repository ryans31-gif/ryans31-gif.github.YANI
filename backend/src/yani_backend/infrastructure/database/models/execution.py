"""Controlled execution persistence models."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from yani_backend.infrastructure.database.base import (
    Base,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)

if TYPE_CHECKING:
    from yani_backend.infrastructure.database.models.conversation import Conversation
    from yani_backend.infrastructure.database.models.project import Project
    from yani_backend.infrastructure.database.models.user import User


class ExecutionPlan(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "execution_plans"
    __table_args__ = (
        CheckConstraint("length(trim(title)) > 0", name="title_not_blank"),
        Index("ix_execution_plans_user_created", "user_id", "created_at"),
        Index("ix_execution_plans_project_status", "project_id", "status"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    conversation_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("conversations.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(20), nullable=False)
    expected_changes: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    network_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    network_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    network_hosts: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    network_credentials_required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    environment_requirements: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    timeout_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    resource_limits: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    approval_status: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    user: Mapped[User] = relationship(foreign_keys=[user_id])
    project: Mapped[Project] = relationship(foreign_keys=[project_id])
    conversation: Mapped[Conversation | None] = relationship(foreign_keys=[conversation_id])
    commands: Mapped[list[ExecutionCommand]] = relationship(
        back_populates="plan",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ExecutionCommand.sequence_number",
    )
    jobs: Mapped[list[ExecutionJob]] = relationship(
        back_populates="plan", cascade="all, delete-orphan", passive_deletes=True
    )


class ExecutionCommand(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "execution_commands"
    __table_args__ = (
        UniqueConstraint("plan_id", "sequence_number", name="uq_execution_commands_plan_sequence"),
        Index("ix_execution_commands_plan_id", "plan_id"),
    )

    plan_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("execution_plans.id", ondelete="CASCADE"), nullable=False
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    executable: Mapped[str] = mapped_column(String(120), nullable=False)
    arguments: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    working_directory: Mapped[str] = mapped_column(String(1000), nullable=False)
    environment_variable_names: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(20), nullable=False)
    expected_output: Mapped[str] = mapped_column(Text, nullable=False)
    expected_changes: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    timeout_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    network_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    network_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    network_hosts: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    network_credentials_required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    stop_plan_on_failure: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    approval_status: Mapped[str] = mapped_column(String(30), nullable=False)
    execution_status: Mapped[str] = mapped_column(String(30), nullable=False)
    exit_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    plan: Mapped[ExecutionPlan] = relationship(back_populates="commands")


class ExecutionJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "execution_jobs"
    __table_args__ = (
        Index("ix_execution_jobs_plan_created", "plan_id", "created_at"),
        Index("ix_execution_jobs_status", "status"),
    )

    plan_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("execution_plans.id", ondelete="CASCADE"), nullable=False
    )
    runner_type: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    queued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    exit_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_truncated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    plan: Mapped[ExecutionPlan] = relationship(back_populates="jobs")
    logs: Mapped[list[ExecutionLog]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ExecutionLog.sequence_number",
    )
    artifacts: Mapped[list[ExecutionArtifact]] = relationship(
        back_populates="job", cascade="all, delete-orphan", passive_deletes=True
    )


class ExecutionLog(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "execution_logs"
    __table_args__ = (
        UniqueConstraint("job_id", "sequence_number", name="uq_execution_logs_job_sequence"),
        Index("ix_execution_logs_job_id", "job_id"),
    )

    job_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("execution_jobs.id", ondelete="CASCADE"), nullable=False
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    stream: Mapped[str] = mapped_column(String(20), nullable=False)
    redacted_content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    job: Mapped[ExecutionJob] = relationship(back_populates="logs")


class PermissionGrant(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "permission_grants"
    __table_args__ = (
        Index("ix_permission_grants_user_project", "user_id", "project_id"),
        Index("ix_permission_grants_expires_at", "expires_at"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=True
    )
    capability: Mapped[str] = mapped_column(String(100), nullable=False)
    scope: Mapped[str] = mapped_column(String(40), nullable=False)
    allowed_categories: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    allowed_directories: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    network_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    modifications_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    maximum_uses: Mapped[int | None] = mapped_column(Integer, nullable=True)
    use_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ExecutionArtifact(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "execution_artifacts"
    __table_args__ = (Index("ix_execution_artifacts_job_id", "job_id"),)

    job_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("execution_jobs.id", ondelete="CASCADE"), nullable=False
    )
    artifact_type: Mapped[str] = mapped_column(String(80), nullable=False)
    relative_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    checksum: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    job: Mapped[ExecutionJob] = relationship(back_populates="artifacts")
