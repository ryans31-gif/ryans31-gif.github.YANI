"""Add transactional plugin event outbox."""

import sqlalchemy as sa
from alembic import op

revision = "20260728_0011"
down_revision = "20260728_0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "plugin_event_outbox",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("environment", sa.String(40), nullable=False),
        sa.Column("event_type", sa.String(120), nullable=False),
        sa.Column("event_version", sa.String(20), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("idempotency_key", sa.String(180), nullable=False, unique=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dead_lettered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_plugin_event_outbox_pending",
        "plugin_event_outbox",
        ["published_at", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_plugin_event_outbox_pending", table_name="plugin_event_outbox")
    op.drop_table("plugin_event_outbox")
