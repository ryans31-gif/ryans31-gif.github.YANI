"""Add bounded specialist-agent orchestration persistence."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260728_0007"
down_revision: str | None = "20260728_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _common() -> list[sa.Column[object]]:
    return [
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    ]


def upgrade() -> None:
    op.create_table(
        "agent_definitions",
        *_common(),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("role", sa.String(80), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("capabilities", sa.JSON(), nullable=False),
        sa.Column("supported_task_types", sa.JSON(), nullable=False),
        sa.Column("default_model_configuration_id", sa.Uuid(), nullable=True),
        sa.Column("model_name", sa.String(160), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("system_prompt_version", sa.String(40), nullable=False),
        sa.Column("maximum_context_tokens", sa.Integer(), nullable=False),
        sa.Column("default_timeout_seconds", sa.Integer(), nullable=False),
        sa.Column("review_responsibilities", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_definitions_role_enabled", "agent_definitions", ["role", "enabled"])
    op.create_table(
        "orchestration_runs",
        *_common(),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("objective", sa.Text(), nullable=False),
        sa.Column("mode", sa.String(30), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("lead_agent_id", sa.Uuid(), nullable=True),
        sa.Column("maximum_concurrent_agents", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_orchestration_runs_user_project",
        "orchestration_runs",
        ["user_id", "project_id", "created_at"],
    )
    op.create_table(
        "agent_tasks",
        *_common(),
        sa.Column("orchestration_run_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_agent_id", sa.Uuid(), nullable=True),
        sa.Column("parent_task_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("required_capabilities", sa.JSON(), nullable=False),
        sa.Column("expected_output", sa.Text(), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("risk_level", sa.String(20), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("context_reference", sa.JSON(), nullable=False),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("maximum_retries", sa.Integer(), nullable=False),
        sa.Column("timeout_seconds", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["orchestration_run_id"], ["orchestration_runs.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["assigned_agent_id"], ["agent_definitions.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_tasks_run_status", "agent_tasks", ["orchestration_run_id", "status"])
    op.create_table(
        "agent_task_dependencies",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("depends_on_task_id", sa.Uuid(), nullable=False),
        sa.Column("dependency_type", sa.String(30), nullable=False),
        sa.Column("required", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["task_id"], ["agent_tasks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["depends_on_task_id"], ["agent_tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_task_dependencies_task", "agent_task_dependencies", ["task_id"])
    op.create_table(
        "agent_results",
        *_common(),
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("agent_id", sa.Uuid(), nullable=False),
        sa.Column("model_configuration_id", sa.Uuid(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("structured_output", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("validation_errors", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["task_id"], ["agent_tasks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["agent_id"], ["agent_definitions.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_results_task", "agent_results", ["task_id"])
    op.create_table(
        "agent_reviews",
        *_common(),
        sa.Column("result_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_agent_id", sa.Uuid(), nullable=False),
        sa.Column("outcome", sa.String(40), nullable=False),
        sa.Column("comments", sa.Text(), nullable=False),
        sa.Column("requested_changes", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["result_id"], ["agent_results.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["reviewer_agent_id"], ["agent_definitions.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_reviews_result", "agent_reviews", ["result_id"])
    op.create_table(
        "agent_conflicts",
        *_common(),
        sa.Column("orchestration_run_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("agents_involved", sa.JSON(), nullable=False),
        sa.Column("task_ids", sa.JSON(), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("options", sa.JSON(), nullable=False),
        sa.Column("recommended_resolution", sa.Text(), nullable=False),
        sa.Column("user_decision_required", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("resolution", sa.Text(), nullable=True),
        sa.Column("resolved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["orchestration_run_id"], ["orchestration_runs.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["resolved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_agent_conflicts_run_status", "agent_conflicts", ["orchestration_run_id", "status"]
    )
    op.create_table(
        "agent_messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("orchestration_run_id", sa.Uuid(), nullable=False),
        sa.Column("source_agent_id", sa.Uuid(), nullable=False),
        sa.Column("target_agent_id", sa.Uuid(), nullable=True),
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("message_type", sa.String(50), nullable=False),
        sa.Column("structured_content", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["orchestration_run_id"], ["orchestration_runs.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["source_agent_id"], ["agent_definitions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["target_agent_id"], ["agent_definitions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["agent_tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_agent_messages_run_created", "agent_messages", ["orchestration_run_id", "created_at"]
    )
    op.create_table(
        "file_task_ownership",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("orchestration_run_id", sa.Uuid(), nullable=False),
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("relative_path", sa.String(1000), nullable=False),
        sa.Column("ownership_type", sa.String(30), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("acquired_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["orchestration_run_id"], ["orchestration_runs.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["task_id"], ["agent_tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_file_task_ownership_run_path",
        "file_task_ownership",
        ["orchestration_run_id", "relative_path"],
    )


def downgrade() -> None:
    for index, table in (
        ("ix_file_task_ownership_run_path", "file_task_ownership"),
        ("ix_agent_messages_run_created", "agent_messages"),
        ("ix_agent_conflicts_run_status", "agent_conflicts"),
        ("ix_agent_reviews_result", "agent_reviews"),
        ("ix_agent_results_task", "agent_results"),
        ("ix_agent_task_dependencies_task", "agent_task_dependencies"),
        ("ix_agent_tasks_run_status", "agent_tasks"),
        ("ix_orchestration_runs_user_project", "orchestration_runs"),
        ("ix_agent_definitions_role_enabled", "agent_definitions"),
    ):
        op.drop_index(index, table_name=table)
    for table in (
        "file_task_ownership",
        "agent_messages",
        "agent_conflicts",
        "agent_reviews",
        "agent_results",
        "agent_task_dependencies",
        "agent_tasks",
        "orchestration_runs",
        "agent_definitions",
    ):
        op.drop_table(table)
