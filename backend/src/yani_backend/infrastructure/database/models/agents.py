"""Persistence for bounded specialist-agent orchestration."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from yani_backend.infrastructure.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class AgentDefinition(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "agent_definitions"
    __table_args__ = (Index("ix_agent_definitions_role_enabled", "role", "enabled"),)

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    capabilities: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    supported_task_types: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    default_model_configuration_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    model_name: Mapped[str] = mapped_column(String(160), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    system_prompt_version: Mapped[str] = mapped_column(String(40), nullable=False)
    maximum_context_tokens: Mapped[int] = mapped_column(Integer, nullable=False)
    default_timeout_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    review_responsibilities: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)


class OrchestrationRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "orchestration_runs"
    __table_args__ = (
        Index("ix_orchestration_runs_user_project", "user_id", "project_id", "created_at"),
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
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    mode: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    lead_agent_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    maximum_concurrent_agents: Mapped[int] = mapped_column(Integer, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class AgentTask(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "agent_tasks"
    __table_args__ = (Index("ix_agent_tasks_run_status", "orchestration_run_id", "status"),)

    orchestration_run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orchestration_runs.id", ondelete="CASCADE"), nullable=False
    )
    assigned_agent_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_definitions.id", ondelete="SET NULL"), nullable=True
    )
    parent_task_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    required_capabilities: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    expected_output: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    risk_level: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    context_reference: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    maximum_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    timeout_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AgentTaskDependency(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "agent_task_dependencies"
    __table_args__ = (Index("ix_agent_task_dependencies_task", "task_id"),)

    task_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_tasks.id", ondelete="CASCADE"), nullable=False
    )
    depends_on_task_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_tasks.id", ondelete="CASCADE"), nullable=False
    )
    dependency_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default="finish_to_start"
    )
    required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AgentResult(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "agent_results"
    __table_args__ = (Index("ix_agent_results_task", "task_id"),)

    task_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_tasks.id", ondelete="CASCADE"), nullable=False
    )
    agent_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_definitions.id", ondelete="RESTRICT"), nullable=False
    )
    model_configuration_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    structured_output: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    confidence: Mapped[float] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    validation_errors: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)


class AgentReview(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "agent_reviews"
    __table_args__ = (Index("ix_agent_reviews_result", "result_id"),)

    result_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_results.id", ondelete="CASCADE"), nullable=False
    )
    reviewer_agent_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_definitions.id", ondelete="RESTRICT"), nullable=False
    )
    outcome: Mapped[str] = mapped_column(String(40), nullable=False)
    comments: Mapped[str] = mapped_column(Text, nullable=False)
    requested_changes: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)


class AgentConflict(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "agent_conflicts"
    __table_args__ = (Index("ix_agent_conflicts_run_status", "orchestration_run_id", "status"),)

    orchestration_run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orchestration_runs.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    agents_involved: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    task_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    evidence: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    options: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    recommended_resolution: Mapped[str] = mapped_column(Text, nullable=False)
    user_decision_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    resolution: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AgentMessage(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "agent_messages"
    __table_args__ = (Index("ix_agent_messages_run_created", "orchestration_run_id", "created_at"),)

    orchestration_run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orchestration_runs.id", ondelete="CASCADE"), nullable=False
    )
    source_agent_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_definitions.id", ondelete="RESTRICT"), nullable=False
    )
    target_agent_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_definitions.id", ondelete="SET NULL"), nullable=True
    )
    task_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_tasks.id", ondelete="CASCADE"), nullable=False
    )
    message_type: Mapped[str] = mapped_column(String(50), nullable=False)
    structured_content: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OrchestrationEvent(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "orchestration_events"
    __table_args__ = (
        Index("ix_orchestration_events_run_sequence", "orchestration_run_id", "sequence"),
    )

    orchestration_run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orchestration_runs.id", ondelete="CASCADE"), nullable=False
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class FileTaskOwnership(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "file_task_ownership"
    __table_args__ = (
        Index("ix_file_task_ownership_run_path", "orchestration_run_id", "relative_path"),
    )

    orchestration_run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orchestration_runs.id", ondelete="CASCADE"), nullable=False
    )
    task_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("agent_tasks.id", ondelete="CASCADE"), nullable=False
    )
    relative_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    ownership_type: Mapped[str] = mapped_column(String(30), nullable=False, default="primary")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="active")
    acquired_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
