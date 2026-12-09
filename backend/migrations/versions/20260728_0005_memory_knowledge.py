"""Add user-controlled memory, knowledge chunks, and retrieval telemetry."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

try:
    from pgvector.sqlalchemy import Vector
except ImportError:  # pragma: no cover
    Vector = sa.JSON  # type: ignore[misc,assignment]

revision: str = "20260728_0005"
down_revision: str | None = "20260719_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            "DO $$ BEGIN CREATE EXTENSION IF NOT EXISTS vector; EXCEPTION WHEN undefined_file THEN NULL; END $$;"
        )
    common = [
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    ]
    op.create_table(
        "memory_items",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("conversation_id", sa.Uuid(), nullable=True),
        sa.Column("scope", sa.String(30), nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("memory_type", sa.String(50), nullable=False),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("structured_data", sa.JSON(), nullable=False),
        sa.Column("source_type", sa.String(40), nullable=False),
        sa.Column("source_id", sa.String(240), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("importance", sa.Float(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("is_pinned", sa.Boolean(), nullable=False),
        sa.Column("requires_confirmation", sa.Boolean(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("superseded_by_id", sa.Uuid(), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        *common,
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_memory_items_user_project_status", "memory_items", ["user_id", "project_id", "status"]
    )
    op.create_index("ix_memory_items_scope_category", "memory_items", ["scope", "category"])
    op.create_index("ix_memory_items_expires_at", "memory_items", ["expires_at"])
    op.create_table(
        "memory_versions",
        sa.Column("memory_item_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("previous_content", sa.Text(), nullable=True),
        sa.Column("new_content", sa.Text(), nullable=False),
        sa.Column("change_reason", sa.String(240), nullable=False),
        sa.Column("changed_by_user_id", sa.Uuid(), nullable=True),
        *[common[0], common[1]],
        sa.ForeignKeyConstraint(["memory_item_id"], ["memory_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["changed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_memory_versions_item_version", "memory_versions", ["memory_item_id", "version_number"]
    )
    op.create_table(
        "knowledge_documents",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("filename", sa.String(500), nullable=False),
        sa.Column("relative_path", sa.String(1000), nullable=False),
        sa.Column("media_type", sa.String(120), nullable=False),
        sa.Column("checksum", sa.String(128), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("parser_name", sa.String(80), nullable=True),
        sa.Column("parser_version", sa.String(40), nullable=True),
        sa.Column("chunk_count", sa.Integer(), nullable=False),
        sa.Column("indexed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_modified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        *common,
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_knowledge_documents_project_status", "knowledge_documents", ["project_id", "status"]
    )
    op.create_index(
        "ix_knowledge_documents_checksum", "knowledge_documents", ["project_id", "checksum"]
    )
    op.create_table(
        "knowledge_chunks",
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("heading_path", sa.String(1000), nullable=True),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("start_line", sa.Integer(), nullable=True),
        sa.Column("end_line", sa.Integer(), nullable=True),
        sa.Column("token_count", sa.Integer(), nullable=False),
        sa.Column("checksum", sa.String(128), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("embedding_model", sa.String(200), nullable=True),
        sa.Column("embedding_dimensions", sa.Integer(), nullable=True),
        sa.Column("embedding", Vector(), nullable=True),
        *[common[0], common[1]],
        sa.ForeignKeyConstraint(["document_id"], ["knowledge_documents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_knowledge_chunks_document_index", "knowledge_chunks", ["document_id", "chunk_index"]
    )
    op.create_index("ix_knowledge_chunks_checksum", "knowledge_chunks", ["checksum"])
    op.create_table(
        "memory_usages",
        sa.Column("memory_item_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("assistant_message_id", sa.Uuid(), nullable=True),
        sa.Column("retrieval_score", sa.Float(), nullable=False),
        sa.Column("retrieval_reason", sa.String(500), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=False),
        *[common[0]],
        sa.ForeignKeyConstraint(["memory_item_id"], ["memory_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assistant_message_id"], ["messages.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_memory_usages_conversation", "memory_usages", ["conversation_id", "used_at"]
    )
    op.create_table(
        "memory_policies",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("memory_enabled", sa.Boolean(), nullable=False),
        sa.Column("session_only", sa.Boolean(), nullable=False),
        sa.Column("allow_project_memory", sa.Boolean(), nullable=False),
        sa.Column("allow_cross_project_preferences", sa.Boolean(), nullable=False),
        sa.Column("automatic_low_risk_memory", sa.Boolean(), nullable=False),
        sa.Column("require_confirmation", sa.Boolean(), nullable=False),
        sa.Column("retention_days", sa.Integer(), nullable=True),
        sa.Column("local_embeddings_only", sa.Boolean(), nullable=False),
        sa.Column("allow_document_ingestion", sa.Boolean(), nullable=False),
        *common,
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_memory_policies_user_project", "memory_policies", ["user_id", "project_id"])
    op.create_table(
        "retrieval_events",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("query_hash", sa.String(128), nullable=False),
        sa.Column("filters", sa.JSON(), nullable=False),
        sa.Column("candidate_count", sa.Integer(), nullable=False),
        sa.Column("selected_count", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        *[common[0]],
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_retrieval_events_user_project",
        "retrieval_events",
        ["user_id", "project_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_retrieval_events_user_project", table_name="retrieval_events")
    op.drop_table("retrieval_events")
    op.drop_index("ix_memory_policies_user_project", table_name="memory_policies")
    op.drop_table("memory_policies")
    op.drop_index("ix_memory_usages_conversation", table_name="memory_usages")
    op.drop_table("memory_usages")
    op.drop_index("ix_knowledge_chunks_checksum", table_name="knowledge_chunks")
    op.drop_index("ix_knowledge_chunks_document_index", table_name="knowledge_chunks")
    op.drop_table("knowledge_chunks")
    op.drop_index("ix_knowledge_documents_checksum", table_name="knowledge_documents")
    op.drop_index("ix_knowledge_documents_project_status", table_name="knowledge_documents")
    op.drop_table("knowledge_documents")
    op.drop_index("ix_memory_versions_item_version", table_name="memory_versions")
    op.drop_table("memory_versions")
    op.drop_index("ix_memory_items_expires_at", table_name="memory_items")
    op.drop_index("ix_memory_items_scope_category", table_name="memory_items")
    op.drop_index("ix_memory_items_user_project_status", table_name="memory_items")
    op.drop_table("memory_items")
