"""Memory policy, persistence, ingestion, and retrieval use cases."""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Any
from uuid import UUID, uuid4

from yani_backend.application.errors import ResourceNotFoundError
from yani_backend.application.memory.conflicts import ConflictDetector, MemoryConflict
from yani_backend.application.memory.embeddings import EmbeddingProvider
from yani_backend.application.memory.exceptions import MemoryPolicyError, SecretContentRejectedError
from yani_backend.application.memory.parsers import ParserRegistry, StructureAwareChunker
from yani_backend.application.memory.policy import (
    MemoryCandidateExtractor,
    MemoryPolicyEngine,
    MemoryPolicyOptions,
)
from yani_backend.application.memory.retrieval import HybridRetriever, MemoryRetrievalPort
from yani_backend.application.memory.schemas import (
    KnowledgeChunkRecord,
    KnowledgeDocumentRecord,
    MemoryCandidate,
    MemoryPolicyRecord,
    MemoryRecord,
    MemoryScope,
    MemorySearchFilters,
    MemoryStatus,
    RetrievalResult,
)
from yani_backend.application.memory.secret_scanner import contains_secret, redact_secrets
from yani_backend.application.memory.vector_store import VectorStore


def _safe_relative_path(relative_path: str) -> str:
    candidate = relative_path.replace("\\", "/").strip()
    path = PurePosixPath(candidate)
    if not candidate or path.is_absolute() or ".." in path.parts or ":" in candidate:
        raise MemoryPolicyError("Knowledge paths must remain workspace-relative")
    sensitive = {".env", ".git", "node_modules", ".venv", "venv", "coverage", "dist", "build"}
    if any(
        part.lower() in sensitive or part.lower().endswith((".pem", ".key", ".p12"))
        for part in path.parts
    ):
        raise MemoryPolicyError("Sensitive or generated paths may not be indexed")
    return str(path)


class MemoryService(MemoryRetrievalPort):
    def __init__(
        self,
        *,
        repository: Any,
        embeddings: EmbeddingProvider,
        vector_store: VectorStore,
        require_confirmation: bool = True,
        max_document_bytes: int = 2_000_000,
    ) -> None:
        self._repository = repository
        self._embeddings = embeddings
        self._vector_store = vector_store
        self._policy = MemoryPolicyEngine()
        self._extractor = MemoryCandidateExtractor()
        self._conflicts = ConflictDetector()
        self._parsers = ParserRegistry()
        self._chunker = StructureAwareChunker()
        self._require_confirmation = require_confirmation
        self._max_document_bytes = max_document_bytes
        self._retriever = HybridRetriever(
            repository=repository, embeddings=embeddings, vector_store=vector_store
        )

    async def policy(self, *, user_id: UUID, project_id: UUID | None) -> MemoryPolicyRecord:
        return await self._repository.get_policy(user_id=user_id, project_id=project_id)  # type: ignore[no-any-return]

    async def update_policy(
        self, *, user_id: UUID, project_id: UUID | None, values: dict[str, Any]
    ) -> MemoryPolicyRecord:
        values = {
            key: value
            for key, value in values.items()
            if key
            in {
                "memory_enabled",
                "session_only",
                "allow_project_memory",
                "allow_cross_project_preferences",
                "automatic_low_risk_memory",
                "require_confirmation",
                "retention_days",
                "local_embeddings_only",
                "allow_document_ingestion",
            }
        }
        if project_id is None and values.get("allow_cross_project_preferences"):
            values["allow_cross_project_preferences"] = False
        return await self._repository.save_policy(  # type: ignore[no-any-return]
            user_id=user_id, project_id=project_id, values=values
        )

    async def suggest(
        self,
        *,
        user_id: UUID,
        project_id: UUID,
        content: str,
        scope: MemoryScope = MemoryScope.PROJECT,
    ) -> MemoryCandidate:
        del user_id, project_id
        return self._extractor.from_explicit_text(content, scope=scope)

    async def create_memory(
        self,
        *,
        user_id: UUID,
        project_id: UUID | None,
        conversation_id: UUID | None,
        candidate: MemoryCandidate,
        explicit_remember: bool = False,
    ) -> MemoryRecord | None:
        policy_record = await self.policy(user_id=user_id, project_id=project_id)
        options = MemoryPolicyOptions(
            policy_record.memory_enabled,
            policy_record.session_only,
            policy_record.allow_project_memory,
            policy_record.allow_cross_project_preferences,
            policy_record.automatic_low_risk_memory,
            policy_record.require_confirmation or self._require_confirmation,
            policy_record.retention_days,
            policy_record.allow_document_ingestion,
        )
        decision = self._policy.decide(
            content=candidate.content,
            scope=candidate.scope,
            source_type=candidate.source,
            explicit_remember=explicit_remember,
            policy=options,
        )
        if decision.action == "session_only":
            return None
        status = MemoryStatus.ACTIVE if decision.action == "store" else MemoryStatus.UNCONFIRMED
        return await self._repository.create_memory(  # type: ignore[no-any-return]
            user_id=user_id,
            project_id=project_id,
            conversation_id=conversation_id,
            candidate=candidate,
            content=decision.content,
            status=status,
            expires_at=decision.expires_at,
        )

    async def find_conflicts(
        self, *, user_id: UUID, project_id: UUID, candidate: MemoryCandidate
    ) -> tuple[MemoryConflict, ...]:
        existing = await self.list_memories(
            user_id=user_id,
            project_id=project_id,
            filters=MemorySearchFilters(
                project_id=project_id,
                memory_type=candidate.proposed_type,
                statuses=(MemoryStatus.ACTIVE, MemoryStatus.UNCONFIRMED, MemoryStatus.STALE),
            ),
        )
        return self._conflicts.find(existing, candidate)

    async def supersede_memory(
        self, *, user_id: UUID, old_memory_id: UUID, new_memory_id: UUID
    ) -> MemoryRecord:
        old = await self.get_memory(user_id=user_id, memory_id=old_memory_id)
        new = await self.get_memory(user_id=user_id, memory_id=new_memory_id)
        if old.project_id != new.project_id:
            raise MemoryPolicyError("Superseded memories must belong to the same project")
        await self._repository.supersede(old_id=old.id, new_id=new.id, user_id=user_id)
        return await self.get_memory(user_id=user_id, memory_id=old.id)

    async def list_memories(
        self, *, user_id: UUID, project_id: UUID | None, filters: MemorySearchFilters
    ) -> tuple[MemoryRecord, ...]:
        return await self._repository.list_memories(  # type: ignore[no-any-return]
            user_id=user_id, project_id=project_id, filters=filters
        )

    async def get_memory(self, *, user_id: UUID, memory_id: UUID) -> MemoryRecord:
        record = await self._repository.get_memory(memory_id=memory_id, user_id=user_id)
        if record is None:
            raise ResourceNotFoundError("Memory", str(memory_id))
        return record  # type: ignore[no-any-return]

    async def update_memory(
        self,
        *,
        user_id: UUID,
        memory_id: UUID,
        title: str | None,
        content: str | None,
        reason: str = "user_edit",
    ) -> MemoryRecord:
        if content is not None and contains_secret(content):
            raise SecretContentRejectedError("Potential secret content cannot be stored")
        record = await self._repository.update_memory(
            memory_id=memory_id, user_id=user_id, title=title, content=content, reason=reason
        )
        if record is None:
            raise ResourceNotFoundError("Memory", str(memory_id))
        return record  # type: ignore[no-any-return]

    async def confirm(self, *, user_id: UUID, memory_id: UUID) -> MemoryRecord:
        record = await self._repository.set_memory_status(
            memory_id=memory_id, user_id=user_id, status=MemoryStatus.ACTIVE
        )
        if record is None:
            raise ResourceNotFoundError("Memory", str(memory_id))
        return record  # type: ignore[no-any-return]

    async def pin(self, *, user_id: UUID, memory_id: UUID, pinned: bool = True) -> MemoryRecord:
        record = await self._repository.set_memory_status(
            memory_id=memory_id, user_id=user_id, status=MemoryStatus.ACTIVE, pinned=pinned
        )
        if record is None:
            raise ResourceNotFoundError("Memory", str(memory_id))
        return record  # type: ignore[no-any-return]

    async def archive(self, *, user_id: UUID, memory_id: UUID) -> MemoryRecord:
        record = await self._repository.set_memory_status(
            memory_id=memory_id, user_id=user_id, status=MemoryStatus.ARCHIVED
        )
        if record is None:
            raise ResourceNotFoundError("Memory", str(memory_id))
        return record  # type: ignore[no-any-return]

    async def delete_memory(self, *, user_id: UUID, memory_id: UUID) -> None:
        record = await self._repository.set_memory_status(
            memory_id=memory_id, user_id=user_id, status=MemoryStatus.DELETED
        )
        if record is None:
            raise ResourceNotFoundError("Memory", str(memory_id))
        await self._vector_store.delete_memory(memory_id)

    async def retrieve(
        self,
        *,
        user_id: UUID,
        project_id: UUID,
        query: str,
        conversation_id: UUID | None = None,
        filters: MemorySearchFilters | None = None,
    ) -> RetrievalResult:
        return await self._retriever.retrieve(
            user_id=user_id,
            project_id=project_id,
            query=query,
            conversation_id=conversation_id,
            filters=filters,
        )

    async def record_usage(
        self,
        *,
        user_id: UUID,
        conversation_id: UUID,
        assistant_message_id: UUID,
        result: RetrievalResult,
    ) -> None:
        """Record which authorized memory items contributed to a response."""
        del user_id  # Repository-level ownership checks remain authoritative.
        for memory in result.memories:
            await self._repository.add_usage(
                memory_id=memory.id,
                conversation_id=conversation_id,
                assistant_message_id=assistant_message_id,
                score=1.0,
                reason="selected by bounded hybrid retrieval",
            )

    async def ingest_document(
        self,
        *,
        user_id: UUID,
        project_id: UUID,
        relative_path: str,
        content: bytes,
        media_type: str = "text/plain",
        filename: str | None = None,
        explicit_override: bool = False,
    ) -> KnowledgeDocumentRecord:
        policy = await self.policy(user_id=user_id, project_id=project_id)
        if not policy.allow_document_ingestion:
            raise MemoryPolicyError("Document ingestion is disabled by policy")
        safe_path = _safe_relative_path(relative_path)
        if len(content) > self._max_document_bytes:
            raise MemoryPolicyError("Document exceeds the configured size limit")
        if contains_secret(content.decode("utf-8", errors="replace")):
            raise SecretContentRejectedError("Potential secret content cannot be indexed")
        if explicit_override and any(
            part.lower() in {".env", ".git", "node_modules", ".venv", "coverage"}
            for part in PurePosixPath(safe_path).parts
        ):
            raise MemoryPolicyError("Sensitive exclusions cannot be overridden")
        checksum = __import__("hashlib").sha256(content).hexdigest()
        previous_documents = await self._repository.list_documents(
            user_id=user_id, project_id=project_id
        )
        previous = next(
            (item for item in previous_documents if item.relative_path == safe_path), None
        )
        document, changed = await self._repository.create_document(
            user_id=user_id,
            project_id=project_id,
            filename=filename or PurePosixPath(safe_path).name,
            relative_path=safe_path,
            media_type=media_type,
            checksum=checksum,
            size_bytes=len(content),
        )
        if not changed:
            return document  # type: ignore[no-any-return]
        if previous is not None and previous.id != document.id:
            await self._vector_store.delete_document(previous.id)
        parser = self._parsers.for_path(safe_path, media_type)
        parsed = parser.parse(content=content, relative_path=safe_path, media_type=media_type)
        drafts = self._chunker.chunk(parsed)
        embeddings = await self._embeddings.embed_texts([draft.content for draft in drafts])
        chunks = tuple(
            KnowledgeChunkRecord(
                id=uuid4(),
                document_id=document.id,
                chunk_index=index,
                content=draft.content,
                heading_path=draft.heading_path,
                page_number=draft.page_number,
                start_line=draft.start_line,
                end_line=draft.end_line,
                token_count=draft.token_count,
                checksum=draft.checksum,
                metadata=draft.metadata
                | {"filename": document.filename, "relative_path": safe_path},
                embedding_model=self._embeddings.model_name,
                embedding_dimensions=self._embeddings.dimensions,
                embedding=embedding,
                project_id=project_id,
            )
            for index, (draft, embedding) in enumerate(zip(drafts, embeddings, strict=True))
        )
        stored = await self._repository.replace_document_chunks(
            document_id=document.id,
            user_id=user_id,
            chunks=chunks,
            parser_name=parsed.parser_name,
            parser_version=parsed.parser_version,
        )
        await self._vector_store.update_chunks(chunks)
        if stored is None:
            raise ResourceNotFoundError("KnowledgeDocument", str(document.id))
        return stored  # type: ignore[no-any-return]

    async def list_documents(
        self, *, user_id: UUID, project_id: UUID
    ) -> tuple[KnowledgeDocumentRecord, ...]:
        return await self._repository.list_documents(user_id=user_id, project_id=project_id)  # type: ignore[no-any-return]

    async def get_document(self, *, user_id: UUID, document_id: UUID) -> KnowledgeDocumentRecord:
        document = await self._repository.get_document(document_id=document_id, user_id=user_id)
        if document is None:
            raise ResourceNotFoundError("KnowledgeDocument", str(document_id))
        return document  # type: ignore[no-any-return]

    async def delete_document(self, *, user_id: UUID, document_id: UUID) -> None:
        document = await self.get_document(user_id=user_id, document_id=document_id)
        await self._repository.delete_document(document_id=document_id, user_id=user_id)
        await self._vector_store.delete_document(document.id)

    async def reindex_document(
        self, *, user_id: UUID, document_id: UUID, content: bytes
    ) -> KnowledgeDocumentRecord:
        document = await self.get_document(user_id=user_id, document_id=document_id)
        return await self.ingest_document(
            user_id=user_id,
            project_id=document.project_id,
            relative_path=document.relative_path,
            content=content,
            media_type=document.media_type,
            filename=document.filename,
        )

    async def clear_project(self, *, user_id: UUID, project_id: UUID) -> int:
        documents = await self.list_documents(user_id=user_id, project_id=project_id)
        count = await self._repository.clear_project(user_id=user_id, project_id=project_id)
        for document in documents:
            await self._vector_store.delete_document(document.id)
        return count  # type: ignore[no-any-return]

    async def cleanup_expired(self) -> int:
        return await self._repository.cleanup_expired()  # type: ignore[no-any-return]

    async def history(self, *, user_id: UUID, memory_id: UUID) -> tuple[Any, ...]:
        await self.get_memory(user_id=user_id, memory_id=memory_id)
        return await self._repository.history(memory_id=memory_id, user_id=user_id)  # type: ignore[no-any-return]

    async def usage(self, *, user_id: UUID, memory_id: UUID) -> tuple[Any, ...]:
        await self.get_memory(user_id=user_id, memory_id=memory_id)
        return await self._repository.usage(memory_id=memory_id, user_id=user_id)  # type: ignore[no-any-return]

    async def index_status(self, *, project_id: UUID | None = None) -> dict[str, int]:
        return await self._vector_store.index_statistics(project_id)

    async def export_project(self, *, user_id: UUID, project_id: UUID) -> dict[str, Any]:
        memories = await self.list_memories(
            user_id=user_id,
            project_id=project_id,
            filters=MemorySearchFilters(project_id=project_id, statuses=tuple(MemoryStatus)),
        )
        documents = await self.list_documents(user_id=user_id, project_id=project_id)
        return {
            "project_id": str(project_id),
            "memories": [
                {
                    "id": str(memory.id),
                    "title": memory.title,
                    "content": redact_secrets(memory.content),
                    "type": memory.memory_type.value,
                    "status": memory.status.value,
                }
                for memory in memories
            ],
            "documents": [
                {
                    "id": str(document.id),
                    "relative_path": document.relative_path,
                    "checksum": document.checksum,
                    "status": document.status.value,
                }
                for document in documents
            ],
        }
