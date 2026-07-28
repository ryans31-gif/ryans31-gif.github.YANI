"""Deterministic memory, parser, policy, and retrieval contracts."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from yani_backend.application.memory.conflicts import ConflictDetector
from yani_backend.application.memory.embeddings import MockEmbeddingProvider
from yani_backend.application.memory.exceptions import (
    SecretContentRejectedError,
    VectorDimensionMismatchError,
)
from yani_backend.application.memory.parsers import (
    CodeHandler,
    MarkdownHandler,
    StructureAwareChunker,
)
from yani_backend.application.memory.policy import (
    MemoryCandidateExtractor,
    MemoryPolicyEngine,
    MemoryPolicyOptions,
)
from yani_backend.application.memory.schemas import (
    KnowledgeChunkRecord,
    MemoryCandidate,
    MemoryRecord,
    MemoryScope,
    MemorySourceType,
    MemoryStatus,
    MemoryType,
)
from yani_backend.application.memory.vector_store import InMemoryVectorStore


@pytest.mark.asyncio
async def test_mock_embeddings_are_deterministic_and_dimension_checked() -> None:
    provider = MockEmbeddingProvider(dimensions=16)
    first = await provider.embed_query("PostgreSQL indexes")
    second = await provider.embed_query("PostgreSQL indexes")
    assert first == second
    assert len(first) == 16
    store = InMemoryVectorStore(dimensions=16)
    chunk = KnowledgeChunkRecord(
        uuid4(), uuid4(), 0, "text", None, None, 1, 1, 1, "hash", embedding=first
    )
    await store.add_chunks((chunk,))
    with pytest.raises(VectorDimensionMismatchError):
        await store.add_chunks(
            (
                chunk.__class__(
                    uuid4(),
                    chunk.document_id,
                    1,
                    "bad",
                    None,
                    None,
                    1,
                    1,
                    1,
                    "hash",
                    embedding=(1.0, 2.0),
                ),
            )
        )


def test_secret_policy_rejects_raw_credentials() -> None:
    policy = MemoryPolicyEngine()
    with pytest.raises(SecretContentRejectedError):
        policy.decide(
            content="API_KEY=real-secret-value",
            scope=MemoryScope.PROJECT,
            source_type=MemorySourceType.USER_STATEMENT,
        )
    decision = policy.decide(
        content="API_KEY=real-secret-value",
        scope=MemoryScope.PROJECT,
        source_type=MemorySourceType.EXECUTION_RESULT,
        policy=MemoryPolicyOptions(require_confirmation=False),
    )
    assert "real-secret-value" not in decision.content


def test_memory_candidates_are_explicit_and_inference_is_not_confirmed() -> None:
    candidate = MemoryCandidateExtractor().from_explicit_text(
        "Use PostgreSQL for durable project state"
    )
    assert candidate.proposed_type is MemoryType.SUMMARY
    assert candidate.requires_confirmation is True
    facts = MemoryCandidateExtractor().low_risk_project_facts({"pyproject.toml": "[project]"})
    assert facts[0].source is MemorySourceType.PROJECT_FILE


def test_structure_aware_parsers_preserve_headings_and_symbols() -> None:
    markdown = MarkdownHandler().parse(
        content=b"# Decision\nUse PostgreSQL\n## Detail\nUse pgvector",
        relative_path="docs/decision.md",
        media_type="text/markdown",
    )
    assert markdown.segments[0].heading_path == "Decision"
    code = CodeHandler().parse(
        content=b"def first():\n    return 1\n\nclass Store:\n    pass",
        relative_path="src/store.py",
        media_type="text/x-python",
    )
    assert [segment.heading_path for segment in code.segments] == ["first", "Store"]
    chunks = StructureAwareChunker(max_tokens=3, overlap_tokens=1).chunk(markdown)
    assert chunks and all(chunk.checksum for chunk in chunks)


@pytest.mark.asyncio
async def test_vector_store_isolates_projects() -> None:
    provider = MockEmbeddingProvider(dimensions=8)
    vector = await provider.embed_query("decision")
    project_a, project_b = uuid4(), uuid4()
    document_a, document_b = uuid4(), uuid4()
    chunks = (
        KnowledgeChunkRecord(
            uuid4(),
            document_a,
            0,
            "A decision",
            None,
            None,
            1,
            1,
            2,
            "a",
            embedding=vector,
            project_id=project_a,
        ),
        KnowledgeChunkRecord(
            uuid4(),
            document_b,
            0,
            "B decision",
            None,
            None,
            1,
            1,
            2,
            "b",
            embedding=vector,
            project_id=project_b,
        ),
    )
    store = InMemoryVectorStore(dimensions=8)
    await store.add_chunks(chunks)
    results = await store.hybrid_search("decision", vector, project_id=project_a, limit=10)
    assert [item[0].content for item in results] == ["A decision"]
    await store.delete_document(document_a)
    assert await store.hybrid_search("decision", vector, project_id=project_a, limit=10) == ()


def test_conflict_detector_preserves_disagreement_for_user_resolution() -> None:
    now = datetime.now(UTC)
    existing = MemoryRecord(
        uuid4(),
        uuid4(),
        None,
        uuid4(),
        None,
        MemoryScope.PROJECT,
        "technology_choice",
        MemoryType.TECHNOLOGY_CHOICE,
        "Database",
        "Use PostgreSQL",
        {},
        MemorySourceType.USER_APPROVED_DECISION,
        None,
        1.0,
        0.8,
        MemoryStatus.ACTIVE,
        False,
        False,
        None,
        None,
        None,
        None,
        now,
        now,
        None,
    )
    candidate = MemoryCandidate(
        MemoryType.TECHNOLOGY_CHOICE,
        "Database",
        "Use SQLite",
        MemorySourceType.USER_STATEMENT,
        MemoryScope.PROJECT,
        0.9,
        0.7,
        "until changed",
        "test",
    )
    conflicts = ConflictDetector().find((existing,), candidate)
    assert len(conflicts) == 1
    assert conflicts[0].existing_id == existing.id
