"""Conversation persistence model."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, Enum, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from yani_backend.domain.value_objects import ConversationStatus
from yani_backend.infrastructure.database.base import (
    Base,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)

if TYPE_CHECKING:
    from yani_backend.infrastructure.database.models.ai import Message
    from yani_backend.infrastructure.database.models.project import Project
    from yani_backend.infrastructure.database.models.task import Task
    from yani_backend.infrastructure.database.models.user import User


class Conversation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A discussion thread within a project."""

    __tablename__ = "conversations"
    __table_args__ = (
        CheckConstraint("length(trim(title)) > 0", name="title_not_blank"),
        Index("ix_conversations_project_updated_at", "project_id", "updated_at"),
        Index("ix_conversations_created_by_id", "created_by_id"),
    )

    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    created_by_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    status: Mapped[ConversationStatus] = mapped_column(
        Enum(
            ConversationStatus,
            name="conversation_status",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
        default=ConversationStatus.ACTIVE,
        server_default=ConversationStatus.ACTIVE.value,
    )

    project: Mapped[Project] = relationship(back_populates="conversations")
    created_by: Mapped[User | None] = relationship(
        back_populates="created_conversations",
        foreign_keys=[created_by_id],
    )
    tasks: Mapped[list[Task]] = relationship(
        back_populates="conversation",
        passive_deletes=True,
    )
    messages: Mapped[list[Message]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Message.created_at",
    )
