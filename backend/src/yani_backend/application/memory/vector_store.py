"""Vector-store abstraction with deterministic and PostgreSQL adapters."""

from collections.abc import Sequence
from math import sqrt
from typing import Any, Protocol
from uuid import UUID

from sqlalchemy import delete, func, select, text

from yani_backend.application.memory.exceptions import (
    VectorDimensionMismatchError,
    VectorStoreUnavailableError,
)
from yani_backend.application.memory.schemas import KnowledgeChunkRecord


class VectorStore(Protocol):
    async def add_chunks(self, chunks: Sequence[KnowledgeChunkRecord]) -> None: ...
    async def update_chunks(self, chunks: Sequence[KnowledgeChunkRecord]) -> None: ...
    async def delete_document(self, document_id: UUID) -> None: ...
    async def delete_memory(self, memory_id: UUID) -> None: ...
    async def semantic_search(
        self, query: Sequence[float], *, project_id: UUID, limit: int
    ) -> tuple[tuple[KnowledgeChunkRecord, float], ...]: ...
    async def hybrid_search(
        self, query: str, query_vector: Sequence[float], *, project_id: UUID, limit: int
    ) -> tuple[tuple[KnowledgeChunkRecord, float], ...]: ...
    async def health_check(self) -> bool: ...
    async def index_statistics(self, project_id: UUID | None = None) -> dict[str, int]: ...


def _cosine(left: Sequence[float], right: Sequence[float]) -> float:
    if len(left) != len(right):
        raise VectorDimensionMismatchError("Vectors have incompatible dimensions")
    denominator = sqrt(sum(item * item for item in left) * sum(item * item for item in right))
    return (
        sum(a * b for a, b in zip(left, right, strict=True)) / denominator if denominator else 0.0
    )


class InMemoryVectorStore:
    def __init__(self, *, dimensions: int) -> None:
        self._dimensions = dimensions
        self._chunks: dict[UUID, KnowledgeChunkRecord] = {}

    def _validate(self, chunk: KnowledgeChunkRecord) -> None:
        if chunk.embedding is not None and len(chunk.embedding) != self._dimensions:
            raise VectorDimensionMismatchError(
                "Chunk embedding dimensions do not match configured store"
            )

    async def add_chunks(self, chunks: Sequence[KnowledgeChunkRecord]) -> None:
        for chunk in chunks:
            self._validate(chunk)
            self._chunks[chunk.id] = chunk

    async def update_chunks(self, chunks: Sequence[KnowledgeChunkRecord]) -> None:
        await self.add_chunks(chunks)

    async def delete_document(self, document_id: UUID) -> None:
        self._chunks = {
            key: value for key, value in self._chunks.items() if value.document_id != document_id
        }

    async def delete_memory(self, memory_id: UUID) -> None:
        del memory_id  # Memory embeddings are optional; relational deletion is authoritative.

    async def semantic_search(
        self, query: Sequence[float], *, project_id: UUID, limit: int
    ) -> tuple[tuple[KnowledgeChunkRecord, float], ...]:
        ranked = []
        for chunk in self._chunks.values():
            if chunk.project_id is not None and chunk.project_id != project_id:
                continue
            if chunk.embedding is None:
                continue
            score = _cosine(query, chunk.embedding)
            ranked.append((chunk, score))
        ranked.sort(key=lambda item: item[1], reverse=True)
        return tuple(ranked[:limit])

    async def hybrid_search(
        self, query: str, query_vector: Sequence[float], *, project_id: UUID, limit: int
    ) -> tuple[tuple[KnowledgeChunkRecord, float], ...]:
        words = {word.lower() for word in query.split() if len(word) > 2}
        ranked = []
        for chunk in self._chunks.values():
            if chunk.project_id is not None and chunk.project_id != project_id:
                continue
            if chunk.embedding is None:
                continue
            semantic = (_cosine(query_vector, chunk.embedding) + 1) / 2
            keyword = sum(1 for word in words if word in chunk.content.lower()) / max(len(words), 1)
            ranked.append((chunk, 0.7 * semantic + 0.3 * keyword))
        ranked.sort(key=lambda item: item[1], reverse=True)
        return tuple(ranked[:limit])

    async def health_check(self) -> bool:
        return True

    async def index_statistics(self, project_id: UUID | None = None) -> dict[str, int]:
        del project_id
        return {
            "chunks": len(self._chunks),
            "vectors": sum(chunk.embedding is not None for chunk in self._chunks.values()),
        }


class PgVectorStore:
    """PostgreSQL adapter.  The repository owns relational writes; this adapter
    validates pgvector availability and provides a safe extension point for
    database-side ANN queries.  It never silently falls back in production.
    """

    def __init__(self, database: object, *, dimensions: int) -> None:
        self._database = database
        self._dimensions = dimensions

    async def health_check(self) -> bool:
        try:
            async with self._database.engine.connect() as connection:  # type: ignore[attr-defined]
                result = await connection.execute(
                    text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
                )
                return result.first() is not None
        except Exception as exc:
            raise VectorStoreUnavailableError("pgvector is unavailable") from exc

    async def add_chunks(self, chunks: Sequence[KnowledgeChunkRecord]) -> None:
        for chunk in chunks:
            if chunk.embedding is not None and len(chunk.embedding) != self._dimensions:
                raise VectorDimensionMismatchError(
                    "Chunk embedding dimensions do not match pgvector"
                )

    async def update_chunks(self, chunks: Sequence[KnowledgeChunkRecord]) -> None:
        await self.add_chunks(chunks)

    async def delete_document(self, document_id: UUID) -> None:
        from yani_backend.infrastructure.database.models import KnowledgeChunk

        async with self._database.session() as session:  # type: ignore[attr-defined]
            await session.execute(
                delete(KnowledgeChunk).where(KnowledgeChunk.document_id == document_id)
            )
            await session.commit()

    async def delete_memory(self, memory_id: UUID) -> None:
        del memory_id

    async def semantic_search(
        self, query: Sequence[float], *, project_id: UUID, limit: int
    ) -> tuple[tuple[KnowledgeChunkRecord, float], ...]:
        if not await self.health_check():
            raise VectorStoreUnavailableError("pgvector is unavailable")
        from yani_backend.infrastructure.database.models import KnowledgeChunk, KnowledgeDocument

        try:
            async with self._database.session() as session:  # type: ignore[attr-defined]
                distance = KnowledgeChunk.embedding.cosine_distance(list(query))
                rows = (
                    await session.execute(
                        select(KnowledgeChunk, KnowledgeDocument)
                        .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
                        .where(
                            KnowledgeDocument.project_id == project_id,
                            KnowledgeDocument.deleted_at.is_(None),
                            KnowledgeChunk.embedding.is_not(None),
                        )
                        .order_by(distance)
                        .limit(limit)
                    )
                ).all()
        except Exception as exc:
            raise VectorStoreUnavailableError("pgvector semantic search failed") from exc
        return tuple((_chunk_to_record(chunk, document), 0.5) for chunk, document in rows)

    async def hybrid_search(
        self, query: str, query_vector: Sequence[float], *, project_id: UUID, limit: int
    ) -> tuple[tuple[KnowledgeChunkRecord, float], ...]:
        semantic = await self.semantic_search(query_vector, project_id=project_id, limit=limit)
        words = [word for word in query.split() if len(word) > 2][:8]
        if not words:
            return semantic
        from yani_backend.infrastructure.database.models import KnowledgeChunk, KnowledgeDocument

        clauses = [KnowledgeChunk.content.ilike(f"%{word}%") for word in words]
        async with self._database.session() as session:  # type: ignore[attr-defined]
            rows = (
                await session.execute(
                    select(KnowledgeChunk, KnowledgeDocument)
                    .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
                    .where(
                        KnowledgeDocument.project_id == project_id,
                        KnowledgeDocument.deleted_at.is_(None),
                        *clauses,
                    )
                    .limit(limit)
                )
            ).all()
        merged = {chunk.id: (chunk, score) for chunk, score in semantic}
        for chunk, document in rows:
            record = _chunk_to_record(chunk, document)
            merged[record.id] = (record, max(merged.get(record.id, (record, 0.0))[1], 0.65))
        return tuple(sorted(merged.values(), key=lambda item: item[1], reverse=True)[:limit])

    async def index_statistics(self, project_id: UUID | None = None) -> dict[str, int]:
        if not await self.health_check():
            raise VectorStoreUnavailableError("pgvector is unavailable")
        from yani_backend.infrastructure.database.models import KnowledgeChunk, KnowledgeDocument

        async with self._database.session() as session:  # type: ignore[attr-defined]
            query = (
                select(func.count(KnowledgeChunk.id))
                .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
                .where(KnowledgeDocument.deleted_at.is_(None))
            )
            vectors = query.where(KnowledgeChunk.embedding.is_not(None))
            if project_id is not None:
                query = query.where(KnowledgeDocument.project_id == project_id)
                vectors = vectors.where(KnowledgeDocument.project_id == project_id)
            return {
                "chunks": int((await session.scalar(query)) or 0),
                "vectors": int((await session.scalar(vectors)) or 0),
            }


def _chunk_to_record(chunk: Any, document: Any) -> KnowledgeChunkRecord:
    return KnowledgeChunkRecord(
        chunk.id,
        chunk.document_id,
        chunk.chunk_index,
        chunk.content,
        chunk.heading_path,
        chunk.page_number,
        chunk.start_line,
        chunk.end_line,
        chunk.token_count,
        chunk.checksum,
        dict(chunk.chunk_metadata or {})
        | {"filename": document.filename, "relative_path": document.relative_path},
        chunk.embedding_model,
        chunk.embedding_dimensions,
        tuple(chunk.embedding) if chunk.embedding is not None else None,
        document.project_id,
    )
