"""User persistence model."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, DateTime, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from yani_backend.infrastructure.database.base import (
    Base,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)
from yani_backend.infrastructure.database.models.associations import project_members, user_roles

if TYPE_CHECKING:
    from yani_backend.infrastructure.database.models.authorization import Role
    from yani_backend.infrastructure.database.models.conversation import Conversation
    from yani_backend.infrastructure.database.models.project import Project
    from yani_backend.infrastructure.database.models.task import Task


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """An authenticated Yani account."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("length(trim(email)) > 3", name="email_not_blank"),
        Index("ix_users_email", "email", unique=True),
    )

    email: Mapped[str] = mapped_column(String(320), nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    is_superuser: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    roles: Mapped[list[Role]] = relationship(
        secondary=user_roles,
        back_populates="users",
        lazy="selectin",
    )
    owned_projects: Mapped[list[Project]] = relationship(
        back_populates="owner",
        cascade="all, delete-orphan",
        passive_deletes=True,
        foreign_keys="Project.owner_id",
    )
    projects: Mapped[list[Project]] = relationship(
        secondary=project_members,
        back_populates="members",
        lazy="selectin",
    )
    created_conversations: Mapped[list[Conversation]] = relationship(
        back_populates="created_by",
        foreign_keys="Conversation.created_by_id",
    )
    created_tasks: Mapped[list[Task]] = relationship(
        back_populates="created_by",
        foreign_keys="Task.created_by_id",
    )
    assigned_tasks: Mapped[list[Task]] = relationship(
        back_populates="assignee",
        foreign_keys="Task.assignee_id",
    )
