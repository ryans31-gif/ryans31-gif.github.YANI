"""Persist ordered orchestration events for replay and multi-instance clients."""

import sqlalchemy as sa
from alembic import op

revision = "20260728_0008"
down_revision = "20260728_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "orchestration_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("orchestration_run_id", sa.Uuid(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(80), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["orchestration_run_id"], ["orchestration_runs.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_orchestration_events_run_sequence",
        "orchestration_events",
        ["orchestration_run_id", "sequence"],
    )


def downgrade() -> None:
    op.drop_index("ix_orchestration_events_run_sequence", table_name="orchestration_events")
    op.drop_table("orchestration_events")
