"""Record encryption, source-release, and retention metadata for backups."""

import sqlalchemy as sa
from alembic import op

revision = "20260829_0014"
down_revision = "20260829_0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("backup_records", sa.Column("kms_key_reference", sa.String(500), nullable=True))
    op.add_column("backup_records", sa.Column("source_release_id", sa.Uuid(), nullable=True))
    op.add_column("backup_records", sa.Column("migration_revision", sa.String(80), nullable=True))
    op.add_column(
        "backup_records",
        sa.Column("retention_days", sa.Integer(), nullable=False, server_default="30"),
    )


def downgrade() -> None:
    op.drop_column("backup_records", "retention_days")
    op.drop_column("backup_records", "migration_revision")
    op.drop_column("backup_records", "source_release_id")
    op.drop_column("backup_records", "kms_key_reference")
