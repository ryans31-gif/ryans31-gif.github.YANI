"""Project workspace HTTP contracts."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10_000)
    problem_statement: str | None = Field(default=None, max_length=10_000)
    intended_users: str | None = Field(default=None, max_length=5_000)
    requirements: str | None = Field(default=None, max_length=20_000)
    technology_stack: list[str] = Field(default_factory=list, max_length=30)
    stage: str = Field(default="planning", min_length=1, max_length=80)
    learning_mode: bool = False


class ProjectResponse(BaseModel):
    id: UUID
    owner_id: UUID
    name: str
    description: str | None
    problem_statement: str | None
    intended_users: str | None
    requirements: str | None
    decisions: str | None
    risks: str | None
    technology_stack: list[str]
    stage: str
    status: str
    learning_mode: bool
    conversation_count: int
    recent_conversation_id: UUID | None
    recent_conversation_title: str | None
    recommended_next_action: str
    created_at: datetime
    updated_at: datetime


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str = Field(pattern="^archived$")
