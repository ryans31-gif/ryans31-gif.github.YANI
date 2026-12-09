"""Add deployment and operations records."""

import sqlalchemy as sa
from alembic import op

revision = "20260828_0012"
down_revision = "20260728_0011"
branch_labels = None
depends_on = None


def _id() -> sa.Column:
    return sa.Column("id", sa.Uuid(), nullable=False)


def upgrade() -> None:
    op.create_table(
        "deployment_environments",
        _id(),
        sa.Column("name", sa.String(80), nullable=False, unique=True),
        sa.Column("environment_type", sa.String(30), nullable=False),
        sa.Column("provider", sa.String(80), nullable=False),
        sa.Column("region", sa.String(120), nullable=True),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("configuration_reference", sa.String(240), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_deployment_environments_type", "deployment_environments", ["environment_type"]
    )
    op.create_table(
        "releases",
        _id(),
        sa.Column("version", sa.String(80), nullable=False),
        sa.Column("source_commit", sa.String(80), nullable=False),
        sa.Column("container_images", sa.JSON(), nullable=False),
        sa.Column("release_notes", sa.Text(), nullable=False),
        sa.Column("migration_summary", sa.Text(), nullable=False),
        sa.Column("checksums", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "deployment_plans",
        _id(),
        sa.Column("environment_id", sa.Uuid(), nullable=False),
        sa.Column("release_id", sa.Uuid(), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column("services_affected", sa.JSON(), nullable=False),
        sa.Column("configuration_changes", sa.JSON(), nullable=False),
        sa.Column("secret_references", sa.JSON(), nullable=False),
        sa.Column("migrations", sa.JSON(), nullable=False),
        sa.Column("infrastructure_changes", sa.JSON(), nullable=False),
        sa.Column("expected_downtime_seconds", sa.Integer(), nullable=False),
        sa.Column("risk_level", sa.String(20), nullable=False),
        sa.Column("strategy", sa.String(30), nullable=False),
        sa.Column("rollback_plan", sa.Text(), nullable=False),
        sa.Column("backup_required", sa.Boolean(), nullable=False),
        sa.Column("approval_status", sa.String(30), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["environment_id"], ["deployment_environments.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["release_id"], ["releases.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_deployment_plans_environment_status",
        "deployment_plans",
        ["environment_id", "approval_status"],
    )
    op.create_table(
        "deployment_runs",
        _id(),
        sa.Column("deployment_plan_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("previous_release_id", sa.Uuid(), nullable=True),
        sa.Column("resulting_release_id", sa.Uuid(), nullable=True),
        sa.Column("health_check_status", sa.String(30), nullable=False),
        sa.Column("rollback_run_id", sa.Uuid(), nullable=True),
        sa.Column("events", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["deployment_plan_id"], ["deployment_plans.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "deployment_approvals",
        _id(),
        sa.Column("deployment_plan_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("decision", sa.String(30), nullable=False),
        sa.Column("comments", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["deployment_plan_id"], ["deployment_plans.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "backup_records",
        _id(),
        sa.Column("environment_id", sa.Uuid(), nullable=False),
        sa.Column("backup_type", sa.String(50), nullable=False),
        sa.Column("storage_reference", sa.String(500), nullable=False),
        sa.Column("checksum", sa.String(128), nullable=False),
        sa.Column("encrypted", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["environment_id"], ["deployment_environments.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "incidents",
        _id(),
        sa.Column("environment_id", sa.Uuid(), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("root_cause", sa.Text(), nullable=True),
        sa.Column("corrective_actions", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["environment_id"], ["deployment_environments.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("incidents")
    op.drop_table("backup_records")
    op.drop_table("deployment_approvals")
    op.drop_table("deployment_runs")
    op.drop_index("ix_deployment_plans_environment_status", table_name="deployment_plans")
    op.drop_table("deployment_plans")
    op.drop_table("releases")
    op.drop_index("ix_deployment_environments_type", table_name="deployment_environments")
    op.drop_table("deployment_environments")
