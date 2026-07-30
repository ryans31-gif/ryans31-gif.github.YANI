from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    RETRYING = "retrying"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobEnvelope(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    user_id: UUID | None = None
    project_id: UUID | None = None
    job_type: str = Field(min_length=1, max_length=120)
    payload_reference: str = Field(min_length=1, max_length=500)
    priority: int = Field(default=0, ge=-10, le=10)
    timeout_seconds: int = Field(default=900, ge=1, le=86400)
    max_retries: int = Field(default=3, ge=0, le=10)
    idempotency_key: str = Field(min_length=1, max_length=180)
    trace_id: str | None = None
    status: JobStatus = JobStatus.QUEUED
    attempts: int = 0
    progress: float = Field(default=0, ge=0, le=1)
    result_reference: str | None = None
    safe_error: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    payload_metadata: dict[str, Any] = Field(default_factory=dict)
