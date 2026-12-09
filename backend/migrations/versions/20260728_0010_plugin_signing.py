"""Add publisher trust and package signature records."""

import sqlalchemy as sa
from alembic import op

revision = "20260728_0010"
down_revision = "20260728_0009"
branch_labels = None
depends_on = None


def _id() -> sa.Column:
    return sa.Column("id", sa.Uuid(), nullable=False)


def upgrade() -> None:
    op.create_table(
        "plugin_publishers",
        _id(),
        sa.Column("publisher_id", sa.String(180), nullable=False),
        sa.Column("display_name", sa.String(160), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("verified", sa.Boolean(), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_plugin_publishers_publisher_id", "plugin_publishers", ["publisher_id"], unique=True
    )
    op.create_table(
        "plugin_publisher_identities",
        _id(),
        sa.Column("publisher_id", sa.Uuid(), nullable=False),
        sa.Column("issuer", sa.String(500), nullable=False),
        sa.Column("subject", sa.String(500), nullable=False),
        sa.Column("key_id", sa.String(300), nullable=True),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["publisher_id"], ["plugin_publishers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_plugin_publisher_identities_subject",
        "plugin_publisher_identities",
        ["issuer", "subject"],
    )
    op.create_table(
        "plugin_trusted_issuers",
        _id(),
        sa.Column("issuer", sa.String(500), nullable=False, unique=True),
        sa.Column("subject_pattern", sa.String(500), nullable=True),
        sa.Column("trust_root", sa.Text(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "plugin_signing_policies",
        _id(),
        sa.Column("environment", sa.String(30), nullable=False),
        sa.Column("require_signature", sa.Boolean(), nullable=False),
        sa.Column("developer_mode", sa.Boolean(), nullable=False),
        sa.Column("allowed_issuers", sa.JSON(), nullable=False),
        sa.Column("allowed_subjects", sa.JSON(), nullable=False),
        sa.Column("trust_root_version", sa.String(80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_plugin_signing_policies_environment",
        "plugin_signing_policies",
        ["environment"],
        unique=True,
    )
    op.create_table(
        "plugin_package_signatures",
        _id(),
        sa.Column("plugin_package_id", sa.Uuid(), nullable=False),
        sa.Column("bundle", sa.JSON(), nullable=False),
        sa.Column("bundle_digest", sa.String(128), nullable=False),
        sa.Column("package_digest", sa.String(128), nullable=False),
        sa.Column("issuer", sa.String(500), nullable=True),
        sa.Column("subject", sa.String(500), nullable=True),
        sa.Column("signature_status", sa.String(30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["plugin_package_id"], ["plugin_packages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_plugin_package_signatures_package", "plugin_package_signatures", ["plugin_package_id"]
    )
    op.create_table(
        "plugin_signature_verifications",
        _id(),
        sa.Column("plugin_package_id", sa.Uuid(), nullable=False),
        sa.Column("verified", sa.Boolean(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("verifier_version", sa.String(80), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["plugin_package_id"], ["plugin_packages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_plugin_signature_verifications_package",
        "plugin_signature_verifications",
        ["plugin_package_id"],
    )
    op.create_table(
        "plugin_revoked_publisher_identities",
        _id(),
        sa.Column("publisher_identity_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["publisher_identity_id"], ["plugin_publisher_identities.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("plugin_revoked_publisher_identities")
    op.drop_index(
        "ix_plugin_signature_verifications_package", table_name="plugin_signature_verifications"
    )
    op.drop_table("plugin_signature_verifications")
    op.drop_index("ix_plugin_package_signatures_package", table_name="plugin_package_signatures")
    op.drop_table("plugin_package_signatures")
    op.drop_index("ix_plugin_signing_policies_environment", table_name="plugin_signing_policies")
    op.drop_table("plugin_signing_policies")
    op.drop_table("plugin_trusted_issuers")
    op.drop_index(
        "ix_plugin_publisher_identities_subject", table_name="plugin_publisher_identities"
    )
    op.drop_table("plugin_publisher_identities")
    op.drop_index("ix_plugin_publishers_publisher_id", table_name="plugin_publishers")
    op.drop_table("plugin_publishers")
