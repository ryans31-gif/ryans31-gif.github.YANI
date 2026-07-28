"""SQLAlchemy adapter for authorized memory and knowledge operations."""

from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import selectinload

from yani_backend.application.memory.schemas import (
    DocumentStatus,
    KnowledgeChunkRecord,
    KnowledgeDocumentRecord,
    MemoryCandidate,
    MemoryPolicyRecord,
    MemoryRecord,
    MemoryScope,
    MemorySearchFilters,
    MemorySourceType,
    MemoryStatus,
    MemoryType,
)
from yani_backend.infrastructure.database import Database
from yani_backend.infrastructure.database.models import (
    KnowledgeChunk,
    KnowledgeDocument,
    MemoryItem,
    MemoryPolicy,
    MemoryUsage,
    MemoryVersion,
    RetrievalEvent,
)


def _memory_record(model: MemoryItem) -> MemoryRecord:
    return MemoryRecord(
        model.id,
        model.user_id,
        model.organization_id,
        model.project_id,
        model.conversation_id,
        MemoryScope(model.scope),
        model.category,
        MemoryType(model.memory_type),
        model.title,
        model.content,
        dict(model.structured_data or {}),
        MemorySourceType(model.source_type),
        model.source_id,
        model.confidence,
        model.importance,
        MemoryStatus(model.status),
        model.is_pinned,
        model.requires_confirmation,
        model.confirmed_at,
        model.last_verified_at,
        model.expires_at,
        model.superseded_by_id,
        model.created_at,
        model.updated_at,
        model.deleted_at,
    )


def _document_record(model: KnowledgeDocument) -> KnowledgeDocumentRecord:
    return KnowledgeDocumentRecord(
        model.id,
        model.user_id,
        model.project_id,
        model.filename,
        model.relative_path,
        model.media_type,
        model.checksum,
        model.size_bytes,
        DocumentStatus(model.status),
        model.parser_name,
        model.parser_version,
        model.chunk_count,
        model.indexed_at,
        model.source_created_at,
        model.source_modified_at,
        model.failure_reason,
        model.created_at,
        model.updated_at,
        model.deleted_at,
    )


def _chunk_record(
    model: KnowledgeChunk, *, project_id: UUID | None = None, metadata: dict[str, Any] | None = None
) -> KnowledgeChunkRecord:
    return KnowledgeChunkRecord(
        model.id,
        model.document_id,
        model.chunk_index,
        model.content,
        model.heading_path,
        model.page_number,
        model.start_line,
        model.end_line,
        model.token_count,
        model.checksum,
        dict(model.chunk_metadata or {}) | (metadata or {}),
        model.embedding_model,
        model.embedding_dimensions,
        tuple(model.embedding) if model.embedding is not None else None,
        project_id,
    )


class SQLAlchemyMemoryRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def create_memory(
        self,
        *,
        user_id: UUID,
        project_id: UUID | None,
        conversation_id: UUID | None,
        candidate: MemoryCandidate,
        content: str,
        status: MemoryStatus,
        expires_at: datetime | None,
    ) -> MemoryRecord:
        now = datetime.now(UTC)
        model = MemoryItem(
            id=uuid4(),
            user_id=user_id,
            project_id=project_id,
            conversation_id=conversation_id,
            scope=candidate.scope.value,
            category=candidate.proposed_type.value,
            memory_type=candidate.proposed_type.value,
            title=candidate.title.strip(),
            content=content.strip(),
            structured_data={},
            source_type=candidate.source.value,
            confidence=candidate.confidence,
            importance=candidate.importance,
            status=status.value,
            requires_confirmation=candidate.requires_confirmation,
            expires_at=expires_at,
            created_at=now,
            updated_at=now,
        )
        async with self._database.session() as session:
            session.add(model)
            await session.commit()
            await session.refresh(model)
            return _memory_record(model)

    async def list_memories(
        self,
        *,
        user_id: UUID,
        project_id: UUID | None,
        filters: MemorySearchFilters,
        limit: int = 100,
    ) -> tuple[MemoryRecord, ...]:
        async with self._database.session() as session:
            query = select(MemoryItem).where(
                MemoryItem.user_id == user_id, MemoryItem.deleted_at.is_(None)
            )
            if project_id is not None:
                query = query.where(MemoryItem.project_id == project_id)
            if filters.scope:
                query = query.where(MemoryItem.scope == filters.scope.value)
            if filters.category:
                query = query.where(MemoryItem.category == filters.category)
            if filters.memory_type:
                query = query.where(MemoryItem.memory_type == filters.memory_type.value)
            if filters.source_type:
                query = query.where(MemoryItem.source_type == filters.source_type.value)
            if filters.statuses:
                query = query.where(
                    MemoryItem.status.in_([item.value for item in filters.statuses])
                )
            if filters.pinned_only:
                query = query.where(MemoryItem.is_pinned.is_(True))
            if filters.confidence_min is not None:
                query = query.where(MemoryItem.confidence >= filters.confidence_min)
            query = query.order_by(
                MemoryItem.is_pinned.desc(),
                MemoryItem.importance.desc(),
                MemoryItem.updated_at.desc(),
            ).limit(min(limit, 500))
            return tuple(_memory_record(item) for item in (await session.scalars(query)).all())

    async def search_memories(
        self,
        *,
        user_id: UUID,
        project_id: UUID,
        query: str,
        filters: MemorySearchFilters,
        limit: int,
    ) -> tuple[MemoryRecord, ...]:
        records = await self.list_memories(
            user_id=user_id, project_id=project_id, filters=filters, limit=limit
        )
        words = {item.lower() for item in query.split() if len(item) > 2}
        return tuple(
            sorted(
                records,
                key=lambda item: (
                    item.is_pinned,
                    sum(word in f"{item.title} {item.content}".lower() for word in words),
                    item.importance,
                    item.confidence,
                ),
                reverse=True,
            )
        )

    async def get_memory(self, *, memory_id: UUID, user_id: UUID) -> MemoryRecord | None:
        async with self._database.session() as session:
            model = await session.scalar(
                select(MemoryItem).where(MemoryItem.id == memory_id, MemoryItem.user_id == user_id)
            )
            return _memory_record(model) if model is not None else None

    async def update_memory(
        self, *, memory_id: UUID, user_id: UUID, title: str | None, content: str | None, reason: str
    ) -> MemoryRecord | None:
        async with self._database.session() as session:
            model = await session.scalar(
                select(MemoryItem).where(
                    MemoryItem.id == memory_id,
                    MemoryItem.user_id == user_id,
                    MemoryItem.deleted_at.is_(None),
                )
            )
            if model is None:
                return None
            previous = model.content
            if title is not None:
                model.title = title.strip()
            if content is not None:
                model.content = content.strip()
            model.updated_at = datetime.now(UTC)
            version = await session.scalar(
                select(MemoryVersion)
                .where(MemoryVersion.memory_item_id == memory_id)
                .order_by(MemoryVersion.version_number.desc())
                .limit(1)
            )
            session.add(
                MemoryVersion(
                    id=uuid4(),
                    memory_item_id=memory_id,
                    version_number=(version.version_number + 1 if version else 1),
                    previous_content=previous,
                    new_content=model.content,
                    change_reason=reason,
                    changed_by_user_id=user_id,
                    created_at=datetime.now(UTC),
                )
            )
            await session.commit()
            await session.refresh(model)
            return _memory_record(model)

    async def set_memory_status(
        self, *, memory_id: UUID, user_id: UUID, status: MemoryStatus, pinned: bool | None = None
    ) -> MemoryRecord | None:
        async with self._database.session() as session:
            model = await session.scalar(
                select(MemoryItem).where(MemoryItem.id == memory_id, MemoryItem.user_id == user_id)
            )
            if model is None:
                return None
            model.status = status.value
            if pinned is not None:
                model.is_pinned = pinned
            if status is MemoryStatus.ACTIVE:
                model.confirmed_at = datetime.now(UTC)
                model.requires_confirmation = False
            if status is MemoryStatus.DELETED:
                model.deleted_at = datetime.now(UTC)
            await session.commit()
            await session.refresh(model)
            return _memory_record(model)

    async def supersede(self, *, old_id: UUID, new_id: UUID, user_id: UUID) -> None:
        async with self._database.session() as session:
            model = await session.scalar(
                select(MemoryItem).where(MemoryItem.id == old_id, MemoryItem.user_id == user_id)
            )
            if model:
                model.status = MemoryStatus.SUPERSEDED.value
                model.superseded_by_id = new_id
                await session.commit()

    async def history(self, *, memory_id: UUID, user_id: UUID) -> tuple[Any, ...]:
        async with self._database.session() as session:
            allowed = await session.scalar(
                select(MemoryItem.id).where(
                    MemoryItem.id == memory_id, MemoryItem.user_id == user_id
                )
            )
            if allowed is None:
                return ()
            return tuple(
                (
                    await session.scalars(
                        select(MemoryVersion)
                        .where(MemoryVersion.memory_item_id == memory_id)
                        .order_by(MemoryVersion.version_number)
                    )
                ).all()
            )

    async def usage(self, *, memory_id: UUID, user_id: UUID) -> tuple[MemoryUsage, ...]:
        async with self._database.session() as session:
            allowed = await session.scalar(
                select(MemoryItem.id).where(
                    MemoryItem.id == memory_id, MemoryItem.user_id == user_id
                )
            )
            if allowed is None:
                return ()
            return tuple(
                (
                    await session.scalars(
                        select(MemoryUsage)
                        .where(MemoryUsage.memory_item_id == memory_id)
                        .order_by(MemoryUsage.used_at.desc())
                    )
                ).all()
            )

    async def add_usage(
        self,
        *,
        memory_id: UUID,
        conversation_id: UUID,
        assistant_message_id: UUID | None,
        score: float,
        reason: str,
    ) -> None:
        async with self._database.session() as session:
            session.add(
                MemoryUsage(
                    id=uuid4(),
                    memory_item_id=memory_id,
                    conversation_id=conversation_id,
                    assistant_message_id=assistant_message_id,
                    retrieval_score=score,
                    retrieval_reason=reason,
                    used_at=datetime.now(UTC),
                )
            )
            await session.commit()

    async def get_policy(self, *, user_id: UUID, project_id: UUID | None) -> MemoryPolicyRecord:
        async with self._database.session() as session:
            model = await session.scalar(
                select(MemoryPolicy).where(
                    MemoryPolicy.user_id == user_id, MemoryPolicy.project_id == project_id
                )
            )
            if model is None:
                return MemoryPolicyRecord(
                    uuid4(),
                    user_id,
                    project_id,
                    True,
                    False,
                    True,
                    False,
                    False,
                    True,
                    None,
                    True,
                    True,
                    datetime.now(UTC),
                    datetime.now(UTC),
                )
            return MemoryPolicyRecord(
                model.id,
                model.user_id,
                model.project_id,
                model.memory_enabled,
                model.session_only,
                model.allow_project_memory,
                model.allow_cross_project_preferences,
                model.automatic_low_risk_memory,
                model.require_confirmation,
                model.retention_days,
                model.local_embeddings_only,
                model.allow_document_ingestion,
                model.created_at,
                model.updated_at,
            )

    async def save_policy(
        self, *, user_id: UUID, project_id: UUID | None, values: dict[str, Any]
    ) -> MemoryPolicyRecord:
        async with self._database.session() as session:
            model = await session.scalar(
                select(MemoryPolicy).where(
                    MemoryPolicy.user_id == user_id, MemoryPolicy.project_id == project_id
                )
            )
            if model is None:
                model = MemoryPolicy(
                    id=uuid4(),
                    user_id=user_id,
                    project_id=project_id,
                    created_at=datetime.now(UTC),
                    updated_at=datetime.now(UTC),
                    **values,
                )
                session.add(model)
            else:
                for key, value in values.items():
                    setattr(model, key, value)
                model.updated_at = datetime.now(UTC)
            await session.commit()
            await session.refresh(model)
            return await self.get_policy(user_id=user_id, project_id=project_id)

    async def create_document(
        self,
        *,
        user_id: UUID,
        project_id: UUID,
        filename: str,
        relative_path: str,
        media_type: str,
        checksum: str,
        size_bytes: int,
    ) -> tuple[KnowledgeDocumentRecord, bool]:
        async with self._database.session() as session:
            existing = await session.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.user_id == user_id,
                    KnowledgeDocument.project_id == project_id,
                    KnowledgeDocument.relative_path == relative_path,
                    KnowledgeDocument.deleted_at.is_(None),
                )
            )
            if existing is not None and existing.checksum == checksum:
                return _document_record(existing), False
            now = datetime.now(UTC)
            if existing is not None:
                existing.status = DocumentStatus.STALE.value
                # Keep the stale document for audit/history, but never leave its
                # old chunks searchable after a source checksum changes.
                await session.execute(
                    delete(KnowledgeChunk).where(KnowledgeChunk.document_id == existing.id)
                )
                await session.flush()
            model = KnowledgeDocument(
                id=uuid4(),
                user_id=user_id,
                project_id=project_id,
                filename=filename,
                relative_path=relative_path,
                media_type=media_type,
                checksum=checksum,
                size_bytes=size_bytes,
                status=DocumentStatus.PENDING.value,
                chunk_count=0,
                created_at=now,
                updated_at=now,
            )
            session.add(model)
            await session.commit()
            await session.refresh(model)
            return _document_record(model), True

    async def list_documents(
        self, *, user_id: UUID, project_id: UUID, limit: int = 100
    ) -> tuple[KnowledgeDocumentRecord, ...]:
        async with self._database.session() as session:
            rows = (
                await session.scalars(
                    select(KnowledgeDocument)
                    .where(
                        KnowledgeDocument.user_id == user_id,
                        KnowledgeDocument.project_id == project_id,
                        KnowledgeDocument.deleted_at.is_(None),
                    )
                    .order_by(KnowledgeDocument.updated_at.desc())
                    .limit(min(limit, 500))
                )
            ).all()
            return tuple(_document_record(item) for item in rows)

    async def get_document(
        self, *, document_id: UUID, user_id: UUID
    ) -> KnowledgeDocumentRecord | None:
        async with self._database.session() as session:
            model = await session.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.id == document_id, KnowledgeDocument.user_id == user_id
                )
            )
            return _document_record(model) if model is not None else None

    async def replace_document_chunks(
        self,
        *,
        document_id: UUID,
        user_id: UUID,
        chunks: tuple[KnowledgeChunkRecord, ...],
        parser_name: str,
        parser_version: str,
    ) -> KnowledgeDocumentRecord | None:
        async with self._database.session() as session:
            document = await session.scalar(
                select(KnowledgeDocument)
                .where(KnowledgeDocument.id == document_id, KnowledgeDocument.user_id == user_id)
                .options(selectinload(KnowledgeDocument.chunks))
            )
            if document is None:
                return None
            await session.execute(
                delete(KnowledgeChunk).where(KnowledgeChunk.document_id == document_id)
            )
            document.chunks = [
                KnowledgeChunk(
                    id=chunk.id,
                    document_id=document_id,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    heading_path=chunk.heading_path,
                    page_number=chunk.page_number,
                    start_line=chunk.start_line,
                    end_line=chunk.end_line,
                    token_count=chunk.token_count,
                    checksum=chunk.checksum,
                    chunk_metadata=chunk.metadata,
                    embedding_model=chunk.embedding_model,
                    embedding_dimensions=chunk.embedding_dimensions,
                    embedding=list(chunk.embedding) if chunk.embedding else None,
                )
                for chunk in chunks
            ]
            document.chunk_count = len(chunks)
            document.parser_name = parser_name
            document.parser_version = parser_version
            document.status = DocumentStatus.INDEXED.value
            document.indexed_at = datetime.now(UTC)
            document.updated_at = datetime.now(UTC)
            await session.commit()
            await session.refresh(document)
            return _document_record(document)

    async def list_chunks(
        self, *, document_id: UUID, user_id: UUID
    ) -> tuple[KnowledgeChunkRecord, ...]:
        async with self._database.session() as session:
            document = await session.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.id == document_id, KnowledgeDocument.user_id == user_id
                )
            )
            if document is None:
                return ()
            rows = (
                await session.scalars(
                    select(KnowledgeChunk)
                    .where(KnowledgeChunk.document_id == document_id)
                    .order_by(KnowledgeChunk.chunk_index)
                )
            ).all()
            return tuple(
                _chunk_record(
                    row,
                    project_id=document.project_id,
                    metadata={
                        "filename": document.filename,
                        "relative_path": document.relative_path,
                    },
                )
                for row in rows
            )

    async def delete_document(self, *, document_id: UUID, user_id: UUID) -> bool:
        async with self._database.session() as session:
            model = await session.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.id == document_id, KnowledgeDocument.user_id == user_id
                )
            )
            if model is None:
                return False
            model.status = DocumentStatus.DELETED.value
            model.deleted_at = datetime.now(UTC)
            await session.execute(
                delete(KnowledgeChunk).where(KnowledgeChunk.document_id == document_id)
            )
            await session.commit()
            return True

    async def record_retrieval_event(
        self,
        *,
        user_id: UUID,
        project_id: UUID | None,
        query: str,
        filters: MemorySearchFilters,
        candidate_count: int,
        selected_count: int,
        duration_ms: int,
    ) -> None:
        async with self._database.session() as session:
            session.add(
                RetrievalEvent(
                    id=uuid4(),
                    user_id=user_id,
                    project_id=project_id,
                    query_hash=sha256(query.encode("utf-8")).hexdigest(),
                    filters={
                        "scope": filters.scope.value if filters.scope else None,
                        "memory_type": filters.memory_type.value if filters.memory_type else None,
                    },
                    candidate_count=candidate_count,
                    selected_count=selected_count,
                    duration_ms=duration_ms,
                    created_at=datetime.now(UTC),
                )
            )
            await session.commit()

    async def clear_project(self, *, user_id: UUID, project_id: UUID) -> int:
        async with self._database.session() as session:
            memories = (
                await session.scalars(
                    select(MemoryItem).where(
                        MemoryItem.user_id == user_id,
                        MemoryItem.project_id == project_id,
                        MemoryItem.deleted_at.is_(None),
                    )
                )
            ).all()
            now = datetime.now(UTC)
            for memory in memories:
                memory.status = MemoryStatus.DELETED.value
                memory.deleted_at = now
            documents = (
                await session.scalars(
                    select(KnowledgeDocument).where(
                        KnowledgeDocument.user_id == user_id,
                        KnowledgeDocument.project_id == project_id,
                        KnowledgeDocument.deleted_at.is_(None),
                    )
                )
            ).all()
            for document in documents:
                document.status = DocumentStatus.DELETED.value
                document.deleted_at = now
            await session.commit()
            return len(memories) + len(documents)

    async def cleanup_expired(self) -> int:
        async with self._database.session() as session:
            now = datetime.now(UTC)
            memories = (
                await session.scalars(
                    select(MemoryItem).where(
                        MemoryItem.expires_at.is_not(None),
                        MemoryItem.expires_at < now,
                        MemoryItem.is_pinned.is_(False),
                        MemoryItem.status.not_in(
                            [MemoryStatus.DELETED.value, MemoryStatus.ARCHIVED.value]
                        ),
                    )
                )
            ).all()
            for memory in memories:
                memory.status = MemoryStatus.ARCHIVED.value
            await session.commit()
            return len(memories)
