"""Add controlled execution plans, jobs, logs, grants, and artifacts.

Revision ID: 20260719_0004
Revises: 20260717_0003
Create Date: 2026-07-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260719_0004"
down_revision: str | None = "20260717_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "execution_plans",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column("risk_level", sa.String(length=20), nullable=False),
        sa.Column("expected_changes", sa.JSON(), nullable=False),
        sa.Column("network_required", sa.Boolean(), nullable=False),
        sa.Column("network_reason", sa.Text(), nullable=True),
        sa.Column("network_hosts", sa.JSON(), nullable=False),
        sa.Column("network_credentials_required", sa.Boolean(), nullable=False),
        sa.Column("environment_requirements", sa.JSON(), nullable=False),
        sa.Column("timeout_seconds", sa.Integer(), nullable=False),
        sa.Column("resource_limits", sa.JSON(), nullable=False),
        sa.Column("approval_status", sa.String(length=30), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "length(trim(title)) > 0", name=op.f("ck_execution_plans_title_not_blank")
        ),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_execution_plans_project_status", "execution_plans", ["project_id", "status"]
    )
    op.create_index("ix_execution_plans_user_created", "execution_plans", ["user_id", "created_at"])
    op.create_table(
        "execution_commands",
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("executable", sa.String(length=120), nullable=False),
        sa.Column("arguments", sa.JSON(), nullable=False),
        sa.Column("working_directory", sa.String(length=1000), nullable=False),
        sa.Column("environment_variable_names", sa.JSON(), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("risk_level", sa.String(length=20), nullable=False),
        sa.Column("expected_output", sa.Text(), nullable=False),
        sa.Column("expected_changes", sa.JSON(), nullable=False),
        sa.Column("timeout_seconds", sa.Integer(), nullable=False),
        sa.Column("network_required", sa.Boolean(), nullable=False),
        sa.Column("network_reason", sa.Text(), nullable=True),
        sa.Column("network_hosts", sa.JSON(), nullable=False),
        sa.Column("network_credentials_required", sa.Boolean(), nullable=False),
        sa.Column("stop_plan_on_failure", sa.Boolean(), nullable=False),
        sa.Column("approval_status", sa.String(length=30), nullable=False),
        sa.Column("execution_status", sa.String(length=30), nullable=False),
        sa.Column("exit_code", sa.Integer(), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["plan_id"], ["execution_plans.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "plan_id", "sequence_number", name="uq_execution_commands_plan_sequence"
        ),
    )
    op.create_index("ix_execution_commands_plan_id", "execution_commands", ["plan_id"])
    op.create_table(
        "execution_jobs",
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("runner_type", sa.String(length=30), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("queued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("exit_code", sa.Integer(), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("output_truncated", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["plan_id"], ["execution_plans.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_execution_jobs_plan_created", "execution_jobs", ["plan_id", "created_at"])
    op.create_index("ix_execution_jobs_status", "execution_jobs", ["status"])
    op.create_table(
        "permission_grants",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("capability", sa.String(length=100), nullable=False),
        sa.Column("scope", sa.String(length=40), nullable=False),
        sa.Column("allowed_categories", sa.JSON(), nullable=False),
        sa.Column("allowed_directories", sa.JSON(), nullable=False),
        sa.Column("network_allowed", sa.Boolean(), nullable=False),
        sa.Column("modifications_allowed", sa.Boolean(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("maximum_uses", sa.Integer(), nullable=True),
        sa.Column("use_count", sa.Integer(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_permission_grants_expires_at", "permission_grants", ["expires_at"])
    op.create_index(
        "ix_permission_grants_user_project", "permission_grants", ["user_id", "project_id"]
    )
    op.create_table(
        "execution_logs",
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("stream", sa.String(length=20), nullable=False),
        sa.Column("redacted_content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["execution_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_id", "sequence_number", name="uq_execution_logs_job_sequence"),
    )
    op.create_index("ix_execution_logs_job_id", "execution_logs", ["job_id"])
    op.create_table(
        "execution_artifacts",
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("artifact_type", sa.String(length=80), nullable=False),
        sa.Column("relative_path", sa.String(length=1000), nullable=False),
        sa.Column("checksum", sa.String(length=128), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["execution_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_execution_artifacts_job_id", "execution_artifacts", ["job_id"])


def downgrade() -> None:
    op.drop_index("ix_execution_artifacts_job_id", table_name="execution_artifacts")
    op.drop_table("execution_artifacts")
    op.drop_index("ix_execution_logs_job_id", table_name="execution_logs")
    op.drop_table("execution_logs")
    op.drop_index("ix_permission_grants_user_project", table_name="permission_grants")
    op.drop_index("ix_permission_grants_expires_at", table_name="permission_grants")
    op.drop_table("permission_grants")
    op.drop_index("ix_execution_jobs_status", table_name="execution_jobs")
    op.drop_index("ix_execution_jobs_plan_created", table_name="execution_jobs")
    op.drop_table("execution_jobs")
    op.drop_index("ix_execution_commands_plan_id", table_name="execution_commands")
    op.drop_table("execution_commands")
    op.drop_index("ix_execution_plans_user_created", table_name="execution_plans")
    op.drop_index("ix_execution_plans_project_status", table_name="execution_plans")
    op.drop_table("execution_plans")
