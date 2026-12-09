"""Memory and knowledge HTTP contracts; embeddings are deliberately absent."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from yani_backend.application.memory.schemas import (
    DocumentStatus,
    MemoryScope,
    MemorySourceType,
    MemoryStatus,
    MemoryType,
)


class MemorySuggestionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID
    conversation_id: UUID | None = None
    content: str = Field(min_length=1, max_length=20_000)
    scope: MemoryScope = MemoryScope.PROJECT


class MemorySuggestionResponse(BaseModel):
    proposed_type: MemoryType
    title: str
    content: str
    source: MemorySourceType
    scope: MemoryScope
    confidence: float
    importance: float
    retention_recommendation: str
    reason: str
    requires_confirmation: bool


class MemoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID | None = None
    conversation_id: UUID | None = None
    title: str = Field(min_length=1, max_length=240)
    content: str = Field(min_length=1, max_length=20_000)
    memory_type: MemoryType = MemoryType.SUMMARY
    scope: MemoryScope = MemoryScope.PROJECT
    source_type: MemorySourceType = MemorySourceType.USER_STATEMENT
    confidence: float = Field(default=0.9, ge=0, le=1)
    importance: float = Field(default=0.5, ge=0, le=1)
    explicit_remember: bool = False


class MemoryResponse(BaseModel):
    id: UUID
    user_id: UUID
    project_id: UUID | None
    conversation_id: UUID | None
    scope: MemoryScope
    category: str
    memory_type: MemoryType
    title: str
    content: str
    structured_data: dict[str, object]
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


class MemoryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=240)
    content: str | None = Field(default=None, min_length=1, max_length=20_000)
    reason: str = Field(default="user_edit", max_length=240)


class MemorySupersede(BaseModel):
    model_config = ConfigDict(extra="forbid")

    replacement_memory_id: UUID


class MemorySearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID
    query: str = Field(min_length=1, max_length=2000)
    scope: MemoryScope | None = None
    memory_type: MemoryType | None = None
    source_type: MemorySourceType | None = None
    statuses: list[MemoryStatus] = Field(
        default_factory=lambda: [MemoryStatus.ACTIVE, MemoryStatus.UNCONFIRMED, MemoryStatus.STALE]
    )
    confidence_min: float | None = Field(default=None, ge=0, le=1)
    pinned_only: bool = False
    limit: int = Field(default=12, ge=1, le=100)
    max_tokens: int = Field(default=4000, ge=100, le=32000)


class CitationResponse(BaseModel):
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


class MemorySearchResponse(BaseModel):
    memories: list[MemoryResponse]
    chunks: list[dict[str, object]]
    citations: list[CitationResponse]
    candidate_count: int
    selected_count: int
    duration_ms: int


class MemoryPolicyUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID | None = None
    memory_enabled: bool | None = None
    session_only: bool | None = None
    allow_project_memory: bool | None = None
    allow_cross_project_preferences: bool | None = None
    automatic_low_risk_memory: bool | None = None
    require_confirmation: bool | None = None
    retention_days: int | None = Field(default=None, ge=1, le=3650)
    local_embeddings_only: bool | None = None
    allow_document_ingestion: bool | None = None


class MemoryPolicyResponse(BaseModel):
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


class KnowledgeDocumentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID
    relative_path: str = Field(min_length=1, max_length=1000)
    filename: str | None = Field(default=None, max_length=500)
    media_type: str = Field(default="text/plain", max_length=120)
    content: str = Field(min_length=1, max_length=2_000_000)


class KnowledgeDocumentResponse(BaseModel):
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


class KnowledgeReindexRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=2_000_000)


class KnowledgeSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID
    query: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=12, ge=1, le=100)
    max_tokens: int = Field(default=4000, ge=100, le=32000)
