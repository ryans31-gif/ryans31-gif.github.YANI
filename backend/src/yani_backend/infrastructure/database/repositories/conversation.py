"""SQLAlchemy persistence for conversations, messages, and safe project context."""

from uuid import UUID

from sqlalchemy import or_, select

from yani_backend.application.ai.prompt_builder import ProjectContext
from yani_backend.application.ai.providers import TokenUsage
from yani_backend.application.services.conversation_service import ConversationRecord
from yani_backend.application.services.message_service import MessageRecord
from yani_backend.domain.value_objects import ConversationStatus, MessageRole, MessageStatus
from yani_backend.infrastructure.database import Database
from yani_backend.infrastructure.database.models import (
    Conversation,
    Message,
    Project,
    project_members,
)


def _conversation_record(model: Conversation) -> ConversationRecord:
    return ConversationRecord(
        id=model.id,
        project_id=model.project_id,
        created_by_id=model.created_by_id,
        title=model.title,
        status=model.status.value,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def _message_record(model: Message) -> MessageRecord:
    return MessageRecord(
        id=model.id,
        conversation_id=model.conversation_id,
        role=model.role,
        content=model.content,
        status=model.status,
        model_name=model.model_name,
        provider_name=model.provider_name,
        input_token_count=model.input_token_count,
        output_token_count=model.output_token_count,
        error_message=model.error_message,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


class SQLAlchemyConversationRepository:
    """Small repository adapter whose methods each define a durable transaction."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def create(self, project_id: UUID, user_id: UUID, title: str) -> ConversationRecord:
        model = Conversation(
            project_id=project_id,
            created_by_id=user_id,
            title=title,
            status=ConversationStatus.ACTIVE,
        )
        async with self._database.session() as session:
            session.add(model)
            await session.commit()
            await session.refresh(model)
        return _conversation_record(model)

    async def get(self, conversation_id: UUID) -> ConversationRecord | None:
        async with self._database.session() as session:
            model = await session.get(Conversation, conversation_id)
        return _conversation_record(model) if model else None

    async def can_access(self, conversation_id: UUID, user_id: UUID) -> bool:
        statement = (
            select(Conversation.id)
            .join(Project, Conversation.project_id == Project.id)
            .outerjoin(project_members, project_members.c.project_id == Project.id)
            .where(
                Conversation.id == conversation_id,
                or_(Project.owner_id == user_id, project_members.c.user_id == user_id),
            )
            .limit(1)
        )
        async with self._database.session() as session:
            return (await session.scalar(statement)) is not None

    async def get_accessible_project(
        self, project_id: UUID, user_id: UUID
    ) -> ProjectContext | None:
        statement = (
            select(Project)
            .outerjoin(project_members, project_members.c.project_id == Project.id)
            .where(
                Project.id == project_id,
                or_(Project.owner_id == user_id, project_members.c.user_id == user_id),
            )
            .limit(1)
        )
        async with self._database.session() as session:
            model = await session.scalar(statement)
        if model is None:
            return None
        stack = model.technology_stack if isinstance(model.technology_stack, list) else []
        return ProjectContext(
            name=model.name,
            description=model.description,
            requirements=model.requirements,
            decisions=model.decisions,
            technology_stack=tuple(str(item) for item in stack),
        )

    async def create_message(
        self,
        *,
        conversation_id: UUID,
        role: MessageRole,
        content: str,
        status: MessageStatus,
        model_name: str | None = None,
        provider_name: str | None = None,
    ) -> MessageRecord:
        model = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            status=status,
            model_name=model_name,
            provider_name=provider_name,
        )
        async with self._database.session() as session:
            session.add(model)
            await session.commit()
            await session.refresh(model)
        return _message_record(model)

    async def list_messages(self, conversation_id: UUID, limit: int) -> tuple[MessageRecord, ...]:
        statement = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(limit)
        )
        async with self._database.session() as session:
            models = tuple((await session.scalars(statement)).all())
        return tuple(_message_record(model) for model in reversed(models))

    async def complete_message(
        self, message_id: UUID, content: str, usage: TokenUsage
    ) -> MessageRecord:
        async with self._database.session() as session:
            model = await session.get_one(Message, message_id)
            model.content = content
            model.status = MessageStatus.COMPLETED
            model.input_token_count = usage.input_tokens
            model.output_token_count = usage.output_tokens
            model.error_message = None
            await session.commit()
            await session.refresh(model)
        return _message_record(model)

    async def list_completed_messages(
        self,
        conversation_id: UUID,
        limit: int,
    ) -> tuple[MessageRecord, ...]:
        statement = (
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.status == MessageStatus.COMPLETED,
            )
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(limit)
        )
        async with self._database.session() as session:
            models = tuple((await session.scalars(statement)).all())
        return tuple(_message_record(model) for model in reversed(models))

    async def fail_message(self, message_id: UUID, error_code: str) -> MessageRecord:
        async with self._database.session() as session:
            model = await session.get_one(Message, message_id)
            model.content = "Response generation failed"
            model.status = MessageStatus.FAILED
            model.error_message = error_code
            await session.commit()
            await session.refresh(model)
        return _message_record(model)

    async def cancel_message(self, message_id: UUID) -> MessageRecord:
        async with self._database.session() as session:
            model = await session.get_one(Message, message_id)
            model.content = "Response generation cancelled"
            model.status = MessageStatus.CANCELLED
            model.error_message = None
            await session.commit()
            await session.refresh(model)
        return _message_record(model)
