"""Add project workspace fields used by the professional web interface.

Revision ID: 20260717_0003
Revises: 20260717_0002
Create Date: 2026-07-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260717_0003"
down_revision: str | None = "20260717_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add non-sensitive project planning and preference fields."""
    op.add_column("projects", sa.Column("problem_statement", sa.Text(), nullable=True))
    op.add_column("projects", sa.Column("intended_users", sa.Text(), nullable=True))
    op.add_column("projects", sa.Column("risks", sa.Text(), nullable=True))
    op.add_column(
        "projects",
        sa.Column("stage", sa.String(length=80), server_default="planning", nullable=False),
    )
    op.add_column(
        "projects",
        sa.Column("status", sa.String(length=40), server_default="active", nullable=False),
    )
    op.add_column(
        "projects",
        sa.Column(
            "learning_mode",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.create_index("ix_projects_status", "projects", ["status"], unique=False)


def downgrade() -> None:
    """Remove web-workspace project fields."""
    op.drop_index("ix_projects_status", table_name="projects")
    op.drop_column("projects", "learning_mode")
    op.drop_column("projects", "status")
    op.drop_column("projects", "stage")
    op.drop_column("projects", "risks")
    op.drop_column("projects", "intended_users")
    op.drop_column("projects", "problem_statement")
