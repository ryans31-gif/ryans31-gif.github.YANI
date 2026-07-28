"""Pure application records for memory, retrieval, and citations."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID


class MemoryScope(StrEnum):
    SESSION = "session"
    CONVERSATION = "conversation"
    PROJECT = "project"
    USER_PREFERENCE = "user_preference"
    ORGANIZATION = "organization"


class MemoryType(StrEnum):
    REQUIREMENT = "requirement"
    CONSTRAINT = "constraint"
    ARCHITECTURE_DECISION = "architecture_decision"
    TECHNOLOGY_CHOICE = "technology_choice"
    USER_PREFERENCE = "user_preference"
    CODING_STANDARD = "coding_standard"
    TASK = "task"
    BUG = "bug"
    SOLUTION = "solution"
    RISK = "risk"
    LESSON_LEARNED = "lesson_learned"
    DEPLOYMENT_DETAIL = "deployment_detail"
    TEST_RESULT = "test_result"
    EXTERNAL_FACT = "external_fact"
    SUMMARY = "summary"
    INFERENCE = "inference"
    TEMPORARY_NOTE = "temporary_note"


class MemoryStatus(StrEnum):
    ACTIVE = "active"
    UNCONFIRMED = "unconfirmed"
    STALE = "stale"
    SUPERSEDED = "superseded"
    ARCHIVED = "archived"
    DELETED = "deleted"


class MemorySourceType(StrEnum):
    USER_STATEMENT = "user_statement"
    USER_APPROVED_DECISION = "user_approved_decision"
    PROJECT_FILE = "project_file"
    IMPORTED_DOCUMENT = "imported_document"
    EXECUTION_RESULT = "execution_result"
    TEST_RESULT = "test_result"
    AI_SUMMARY = "AI_summary"
    AI_INFERENCE = "AI_inference"
    EXTERNAL_REFERENCE = "external_reference"


class DocumentStatus(StrEnum):
    PENDING = "pending"
    INDEXING = "indexing"
    INDEXED = "indexed"
    STALE = "stale"
    FAILED = "failed"
    DELETED = "deleted"


@dataclass(frozen=True, slots=True)
class MemoryCandidate:
    proposed_type: MemoryType
    title: str
    content: str
    source: MemorySourceType
    scope: MemoryScope
    confidence: float
    importance: float
    retention_recommendation: str
    reason: str
    requires_confirmation: bool = True


@dataclass(frozen=True, slots=True)
class MemoryRecord:
    id: UUID
    user_id: UUID
    organization_id: UUID | None
    project_id: UUID | None
    conversation_id: UUID | None
    scope: MemoryScope
    category: str
    memory_type: MemoryType
    title: str
    content: str
    structured_data: dict[str, Any]
    source_type: MemorySourceType
    source_id: str | None
    confidence: float
    importance: float
    status: MemoryStatus
    is_pinned: bool
    requires_confirmation: bool
    confirmed_at: datetime | None
    last_verified_at: datetime | None
    expires_at: datetime | None
    superseded_by_id: UUID | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None


@dataclass(frozen=True, slots=True)
class MemoryVersionRecord:
    id: UUID
    memory_item_id: UUID
    version_number: int
    previous_content: str | None
    new_content: str
    change_reason: str
    changed_by_user_id: UUID | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class MemoryPolicyRecord:
    id: UUID
    user_id: UUID
    project_id: UUID | None
    memory_enabled: bool
    session_only: bool
    allow_project_memory: bool
    allow_cross_project_preferences: bool
    automatic_low_risk_memory: bool
    require_confirmation: bool
    retention_days: int | None
    local_embeddings_only: bool
    allow_document_ingestion: bool
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class KnowledgeChunkRecord:
    id: UUID
    document_id: UUID
    chunk_index: int
    content: str
    heading_path: str | None
    page_number: int | None
    start_line: int | None
    end_line: int | None
    token_count: int
    checksum: str
    metadata: dict[str, Any] = field(default_factory=dict)
    embedding_model: str | None = None
    embedding_dimensions: int | None = None
    embedding: tuple[float, ...] | None = None
    project_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class KnowledgeDocumentRecord:
    id: UUID
    user_id: UUID
    project_id: UUID
    filename: str
    relative_path: str
    media_type: str
    checksum: str
    size_bytes: int
    status: DocumentStatus
    parser_name: str | None
    parser_version: str | None
    chunk_count: int
    indexed_at: datetime | None
    source_created_at: datetime | None
    source_modified_at: datetime | None
    failure_reason: str | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None


@dataclass(frozen=True, slots=True)
class MemorySearchFilters:
    scope: MemoryScope | None = None
    project_id: UUID | None = None
    conversation_id: UUID | None = None
    category: str | None = None
    memory_type: MemoryType | None = None
    statuses: tuple[MemoryStatus, ...] = (
        MemoryStatus.ACTIVE,
        MemoryStatus.UNCONFIRMED,
        MemoryStatus.STALE,
    )
    source_type: MemorySourceType | None = None
    confidence_min: float | None = None
    pinned_only: bool = False
    limit: int = 12
    max_tokens: int = 4000


@dataclass(frozen=True, slots=True)
class Citation:
    kind: str
    source_id: str
    title: str
    relative_path: str | None = None
    heading_path: str | None = None
    page_number: int | None = None
    start_line: int | None = None
    end_line: int | None = None
    chunk_id: UUID | None = None
    checksum: str | None = None
    status: str | None = None
    confirmed_at: datetime | None = None
    last_verified_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class RetrievalResult:
    memories: tuple[MemoryRecord, ...]
    chunks: tuple[KnowledgeChunkRecord, ...]
    citations: tuple[Citation, ...]
    candidate_count: int
    selected_count: int
    duration_ms: int
    conflicts: tuple[tuple[UUID, UUID], ...] = ()
