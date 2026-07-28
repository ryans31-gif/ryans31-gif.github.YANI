"""Authorization-first hybrid retrieval and context-budget enforcement."""

from __future__ import annotations

from time import monotonic
from typing import Protocol
from uuid import UUID

from yani_backend.application.memory.embeddings import EmbeddingProvider
from yani_backend.application.memory.schemas import (
    Citation,
    KnowledgeChunkRecord,
    MemoryRecord,
    MemorySearchFilters,
    MemoryStatus,
    RetrievalResult,
)
from yani_backend.application.memory.vector_store import VectorStore


class MemoryRepositoryPort(Protocol):
    async def search_memories(
        self,
        *,
        user_id: UUID,
        project_id: UUID,
        query: str,
        filters: MemorySearchFilters,
        limit: int,
    ) -> tuple[MemoryRecord, ...]: ...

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
    ) -> None: ...


class MemoryRetrievalPort:
    async def retrieve(
        self,
        *,
        user_id: UUID,
        project_id: UUID,
        query: str,
        conversation_id: UUID | None = None,
        filters: MemorySearchFilters | None = None,
    ) -> RetrievalResult:  # pragma: no cover - protocol-like base
        raise NotImplementedError

    async def record_usage(
        self,
        *,
        user_id: UUID,
        conversation_id: UUID,
        assistant_message_id: UUID,
        result: RetrievalResult,
    ) -> None:
        """Persist usage metadata without coupling the orchestrator to storage."""
        del user_id, conversation_id, assistant_message_id, result


def _tokens(value: str) -> int:
    return max(1, len(value) // 4)


class HybridRetriever(MemoryRetrievalPort):
    def __init__(
        self,
        *,
        repository: MemoryRepositoryPort,
        embeddings: EmbeddingProvider,
        vector_store: VectorStore,
        max_candidates: int = 50,
        max_selected: int = 12,
        max_tokens: int = 4000,
        min_score: float = 0.05,
    ) -> None:
        self._repository = repository
        self._embeddings = embeddings
        self._vector_store = vector_store
        self._max_candidates = max_candidates
        self._max_selected = max_selected
        self._max_tokens = max_tokens
        self._min_score = min_score

    async def retrieve(
        self,
        *,
        user_id: UUID,
        project_id: UUID,
        query: str,
        conversation_id: UUID | None = None,
        filters: MemorySearchFilters | None = None,
    ) -> RetrievalResult:
        del conversation_id
        started = monotonic()
        active_filters = filters or MemorySearchFilters(
            project_id=project_id, limit=self._max_selected, max_tokens=self._max_tokens
        )
        # The repository method always applies user and project predicates before returning records.
        memories = await self._repository.search_memories(
            user_id=user_id,
            project_id=project_id,
            query=query,
            filters=active_filters,
            limit=self._max_candidates,
        )
        query_vector = await self._embeddings.embed_query(query)
        chunks_ranked = await self._vector_store.hybrid_search(
            query, query_vector, project_id=project_id, limit=self._max_candidates
        )
        chunks = [chunk for chunk, score in chunks_ranked if score >= self._min_score]
        selected_memories: list[MemoryRecord] = []
        selected_chunks: list[KnowledgeChunkRecord] = []
        budget = active_filters.max_tokens
        for memory in memories:
            if memory.status in {
                MemoryStatus.DELETED,
                MemoryStatus.SUPERSEDED,
                MemoryStatus.ARCHIVED,
            }:
                continue
            cost = _tokens(memory.content)
            if (
                cost <= budget
                and len(selected_memories) + len(selected_chunks) < active_filters.limit
            ):
                selected_memories.append(memory)
                budget -= cost
        for chunk in chunks:
            cost = chunk.token_count
            if (
                cost <= budget
                and len(selected_memories) + len(selected_chunks) < active_filters.limit
            ):
                selected_chunks.append(chunk)
                budget -= cost
        citations = tuple(self._memory_citation(memory) for memory in selected_memories) + tuple(
            self._chunk_citation(chunk) for chunk in selected_chunks
        )
        duration_ms = int((monotonic() - started) * 1000)
        await self._repository.record_retrieval_event(
            user_id=user_id,
            project_id=project_id,
            query=query,
            filters=active_filters,
            candidate_count=len(memories) + len(chunks),
            selected_count=len(selected_memories) + len(selected_chunks),
            duration_ms=duration_ms,
        )
        return RetrievalResult(
            tuple(selected_memories),
            tuple(selected_chunks),
            citations,
            len(memories) + len(chunks),
            len(selected_memories) + len(selected_chunks),
            duration_ms,
        )

    @staticmethod
    def _memory_citation(memory: MemoryRecord) -> Citation:
        return Citation(
            "memory",
            str(memory.id),
            memory.title,
            status=memory.status.value,
            confirmed_at=memory.confirmed_at,
            last_verified_at=memory.last_verified_at,
        )

    @staticmethod
    def _chunk_citation(chunk: KnowledgeChunkRecord) -> Citation:
        return Citation(
            "knowledge",
            str(chunk.document_id),
            chunk.metadata.get("filename", "Knowledge document"),
            relative_path=chunk.metadata.get("relative_path"),
            heading_path=chunk.heading_path,
            page_number=chunk.page_number,
            start_line=chunk.start_line,
            end_line=chunk.end_line,
            chunk_id=chunk.id,
            checksum=chunk.checksum,
        )
