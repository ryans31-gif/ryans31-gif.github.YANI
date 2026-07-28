"""Allow pgvector dimensions to be selected by the configured embedding provider."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

try:
    from pgvector.sqlalchemy import Vector
except ImportError:  # pragma: no cover
    Vector = sa.JSON  # type: ignore[misc,assignment]

revision: str = "20260728_0006"
down_revision: str | None = "20260728_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.alter_column(
            "knowledge_chunks",
            "embedding",
            existing_type=Vector(64),
            type_=Vector(),
            existing_nullable=True,
            postgresql_using="embedding::vector",
        )


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.alter_column(
            "knowledge_chunks",
            "embedding",
            existing_type=Vector(),
            type_=Vector(64),
            existing_nullable=True,
            postgresql_using="embedding::vector(64)",
        )
