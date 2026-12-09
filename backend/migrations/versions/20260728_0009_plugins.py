"""Add the core-controlled plugin platform tables."""

import sqlalchemy as sa
from alembic import op

revision = "20260728_0009"
down_revision = "20260728_0008"
branch_labels = None
depends_on = None


def _id() -> sa.Column:
    return sa.Column("id", sa.Uuid(), nullable=False)


def upgrade() -> None:
    op.create_table(
        "plugin_packages",
        _id(),
        sa.Column("plugin_id", sa.String(180), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("version", sa.String(80), nullable=False),
        sa.Column("publisher_name", sa.String(160), nullable=False),
        sa.Column("publisher_verified", sa.Boolean(), nullable=False),
        sa.Column("package_source", sa.String(500), nullable=False),
        sa.Column("package_checksum", sa.String(128), nullable=False),
        sa.Column("manifest", sa.JSON(), nullable=False),
        sa.Column("signature_status", sa.String(30), nullable=False),
        sa.Column("trust_level", sa.String(30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_plugin_packages_plugin_version", "plugin_packages", ["plugin_id", "version"]
    )
    op.create_table(
        "installed_plugins",
        _id(),
        sa.Column("plugin_package_id", sa.Uuid(), nullable=False),
        sa.Column("installed_version", sa.String(80), nullable=False),
        sa.Column("previous_version", sa.String(80), nullable=True),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("installed_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("installed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_health_check_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_count", sa.Integer(), nullable=False),
        sa.Column("crash_count", sa.Integer(), nullable=False),
        sa.Column("quarantined_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("configuration", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["plugin_package_id"], ["plugin_packages.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["installed_by_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_installed_plugins_user_status", "installed_plugins", ["installed_by_user_id", "status"]
    )
    op.create_table(
        "plugin_permission_grants",
        _id(),
        sa.Column("installed_plugin_id", sa.Uuid(), nullable=False),
        sa.Column("capability", sa.String(160), nullable=False),
        sa.Column("scope", sa.String(20), nullable=False),
        sa.Column("decision", sa.String(20), nullable=False),
        sa.Column("required", sa.Boolean(), nullable=False),
        sa.Column("granted_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["installed_plugin_id"], ["installed_plugins.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["granted_by_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_plugin_permission_grants_plugin", "plugin_permission_grants", ["installed_plugin_id"]
    )
    op.create_table(
        "plugin_capabilities",
        _id(),
        sa.Column("installed_plugin_id", sa.Uuid(), nullable=False),
        sa.Column("capability_name", sa.String(180), nullable=False),
        sa.Column("capability_version", sa.String(80), nullable=False),
        sa.Column("input_schema", sa.JSON(), nullable=False),
        sa.Column("output_schema", sa.JSON(), nullable=False),
        sa.Column("required_permissions", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["installed_plugin_id"], ["installed_plugins.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_plugin_capabilities_name", "plugin_capabilities", ["capability_name"])
    op.create_table(
        "plugin_dependencies",
        _id(),
        sa.Column("installed_plugin_id", sa.Uuid(), nullable=False),
        sa.Column("dependency_plugin_id", sa.String(180), nullable=False),
        sa.Column("version_constraint", sa.String(120), nullable=False),
        sa.Column("required", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["installed_plugin_id"], ["installed_plugins.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "plugin_migrations",
        _id(),
        sa.Column("installed_plugin_id", sa.Uuid(), nullable=False),
        sa.Column("migration_id", sa.String(180), nullable=False),
        sa.Column("version", sa.String(80), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("reversible", sa.Boolean(), nullable=False),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rolled_back_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["installed_plugin_id"], ["installed_plugins.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "plugin_health_records",
        _id(),
        sa.Column("installed_plugin_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("resource_usage", sa.JSON(), nullable=False),
        sa.Column("error_code", sa.String(80), nullable=True),
        sa.Column("safe_error_message", sa.Text(), nullable=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["installed_plugin_id"], ["installed_plugins.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "plugin_audit_events",
        _id(),
        sa.Column("installed_plugin_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(80), nullable=False),
        sa.Column("safe_details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["installed_plugin_id"], ["installed_plugins.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_plugin_audit_events_plugin_created",
        "plugin_audit_events",
        ["installed_plugin_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_plugin_audit_events_plugin_created", table_name="plugin_audit_events")
    op.drop_table("plugin_audit_events")
    op.drop_table("plugin_health_records")
    op.drop_table("plugin_migrations")
    op.drop_table("plugin_dependencies")
    op.drop_index("ix_plugin_capabilities_name", table_name="plugin_capabilities")
    op.drop_table("plugin_capabilities")
    op.drop_index("ix_plugin_permission_grants_plugin", table_name="plugin_permission_grants")
    op.drop_table("plugin_permission_grants")
    op.drop_index("ix_installed_plugins_user_status", table_name="installed_plugins")
    op.drop_table("installed_plugins")
    op.drop_index("ix_plugin_packages_plugin_version", table_name="plugin_packages")
    op.drop_table("plugin_packages")
