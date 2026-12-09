"""Seed the built-in deployment environments used by Track A and Track B."""

from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision = "20260829_0013"
down_revision = "20260828_0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    environments = sa.table(
        "deployment_environments",
        sa.column("id", sa.Uuid()),
        sa.column("name", sa.String()),
        sa.column("environment_type", sa.String()),
        sa.column("provider", sa.String()),
        sa.column("region", sa.String()),
        sa.column("status", sa.String()),
        sa.column("configuration_reference", sa.String()),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    now = datetime.now(UTC)
    op.bulk_insert(
        environments,
        [
            {
                "id": "00000000-0000-0000-0000-000000000001",
                "name": "development",
                "environment_type": "development",
                "provider": "docker-compose",
                "region": None,
                "status": "ready",
                "configuration_reference": "YANI_DEVELOPMENT_CONFIG",
                "created_at": now,
                "updated_at": now,
            },
            {
                "id": "00000000-0000-0000-0000-000000000002",
                "name": "test",
                "environment_type": "test",
                "provider": "docker-compose",
                "region": None,
                "status": "ready",
                "configuration_reference": "YANI_TEST_CONFIG",
                "created_at": now,
                "updated_at": now,
            },
            {
                "id": "00000000-0000-0000-0000-000000000003",
                "name": "staging",
                "environment_type": "staging",
                "provider": "docker-compose",
                "region": None,
                "status": "ready",
                "configuration_reference": "YANI_STAGING_CONFIG",
                "created_at": now,
                "updated_at": now,
            },
            {
                "id": "00000000-0000-0000-0000-000000000004",
                "name": "production",
                "environment_type": "production",
                "provider": "external",
                "region": None,
                "status": "ready",
                "configuration_reference": "YANI_PRODUCTION_CONFIG",
                "created_at": now,
                "updated_at": now,
            },
        ],
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            "DELETE FROM deployment_environments "
            "WHERE id IN ("
            "'00000000-0000-0000-0000-000000000001',"
            "'00000000-0000-0000-0000-000000000002',"
            "'00000000-0000-0000-0000-000000000003',"
            "'00000000-0000-0000-0000-000000000004'"
            ")"
        )
    )
