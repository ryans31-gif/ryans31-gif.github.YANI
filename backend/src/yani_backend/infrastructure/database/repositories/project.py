"""SQLAlchemy project workspace persistence adapter."""

from uuid import UUID

from sqlalchemy import ColumnElement, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from yani_backend.application.services.conversation_service import ConversationRecord
from yani_backend.application.services.project_service import ProjectRecord
from yani_backend.infrastructure.database import Database
from yani_backend.infrastructure.database.models import Conversation, Project, project_members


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


def _accessible(user_id: UUID) -> ColumnElement[bool]:
    membership = exists().where(
        project_members.c.project_id == Project.id,
        project_members.c.user_id == user_id,
    )
    return or_(Project.owner_id == user_id, membership)


class SQLAlchemyProjectRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def _record(self, session: AsyncSession, model: Project) -> ProjectRecord:
        conversation_count = await session.scalar(
            select(func.count(Conversation.id)).where(Conversation.project_id == model.id)
        )
        recent = await session.scalar(
            select(Conversation)
            .where(Conversation.project_id == model.id)
            .order_by(Conversation.updated_at.desc())
            .limit(1)
        )
        stack = model.technology_stack if isinstance(model.technology_stack, list) else []
        return ProjectRecord(
            id=model.id,
            owner_id=model.owner_id,
            name=model.name,
            description=model.description,
            problem_statement=model.problem_statement,
            intended_users=model.intended_users,
            requirements=model.requirements,
            decisions=model.decisions,
            risks=model.risks,
            technology_stack=tuple(str(item) for item in stack),
            stage=model.stage,
            status=model.status,
            learning_mode=model.learning_mode,
            conversation_count=conversation_count or 0,
            recent_conversation_id=recent.id if recent else None,
            recent_conversation_title=recent.title if recent else None,
            created_at=model.created_at,
            updated_at=recent.updated_at
            if recent and recent.updated_at > model.updated_at
            else model.updated_at,
        )

    async def list_for_user(self, user_id: UUID) -> tuple[ProjectRecord, ...]:
        statement = select(Project).where(_accessible(user_id)).order_by(Project.updated_at.desc())
        async with self._database.session() as session:
            models = tuple((await session.scalars(statement)).all())
            return tuple([await self._record(session, model) for model in models])

    async def get_for_user(self, project_id: UUID, user_id: UUID) -> ProjectRecord | None:
        statement = select(Project).where(Project.id == project_id, _accessible(user_id)).limit(1)
        async with self._database.session() as session:
            model = await session.scalar(statement)
            return await self._record(session, model) if model is not None else None

    async def create_project(
        self,
        *,
        user_id: UUID,
        name: str,
        description: str | None,
        problem_statement: str | None,
        intended_users: str | None,
        requirements: str | None,
        technology_stack: tuple[str, ...],
        stage: str,
        learning_mode: bool,
    ) -> ProjectRecord:
        model = Project(
            owner_id=user_id,
            name=name,
            description=description,
            problem_statement=problem_statement,
            intended_users=intended_users,
            requirements=requirements,
            technology_stack=list(technology_stack),
            stage=stage,
            learning_mode=learning_mode,
        )
        async with self._database.session() as session:
            session.add(model)
            await session.commit()
            await session.refresh(model)
            return await self._record(session, model)

    async def archive_project(self, project_id: UUID, user_id: UUID) -> ProjectRecord | None:
        async with self._database.session() as session:
            model = await session.scalar(
                select(Project).where(Project.id == project_id, Project.owner_id == user_id)
            )
            if model is None:
                return None
            model.status = "archived"
            await session.commit()
            await session.refresh(model)
            return await self._record(session, model)

    async def list_conversations(
        self, project_id: UUID, user_id: UUID
    ) -> tuple[ConversationRecord, ...] | None:
        async with self._database.session() as session:
            accessible = await session.scalar(
                select(Project.id).where(Project.id == project_id, _accessible(user_id)).limit(1)
            )
            if accessible is None:
                return None
            models = tuple(
                (
                    await session.scalars(
                        select(Conversation)
                        .where(Conversation.project_id == project_id)
                        .order_by(Conversation.updated_at.desc())
                    )
                ).all()
            )
        return tuple(_conversation_record(model) for model in models)

    async def rename_conversation(
        self, conversation_id: UUID, user_id: UUID, title: str
    ) -> ConversationRecord | None:
        statement = (
            select(Conversation)
            .join(Project, Conversation.project_id == Project.id)
            .where(Conversation.id == conversation_id, _accessible(user_id))
            .limit(1)
        )
        async with self._database.session() as session:
            model = await session.scalar(statement)
            if model is None:
                return None
            model.title = title
            await session.commit()
            await session.refresh(model)
        return _conversation_record(model)
