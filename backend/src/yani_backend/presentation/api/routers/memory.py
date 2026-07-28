"""Authenticated memory center and knowledge-library endpoints."""

from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from yani_backend.application.memory.exceptions import MemoryPolicyError
from yani_backend.application.memory.schemas import (
    KnowledgeDocumentRecord,
    MemoryCandidate,
    MemoryRecord,
    MemorySearchFilters,
    RetrievalResult,
)
from yani_backend.application.services import MemoryService, ProjectService
from yani_backend.presentation.api.dependencies import (
    get_current_user_id,
    get_memory_service,
    get_project_service,
)
from yani_backend.presentation.api.schemas.memory import (
    CitationResponse,
    KnowledgeDocumentCreate,
    KnowledgeDocumentResponse,
    KnowledgeReindexRequest,
    KnowledgeSearchRequest,
    MemoryCreate,
    MemoryPolicyResponse,
    MemoryPolicyUpdate,
    MemoryResponse,
    MemorySearchRequest,
    MemorySearchResponse,
    MemorySuggestionCreate,
    MemorySuggestionResponse,
    MemorySupersede,
    MemoryUpdate,
)

router = APIRouter(tags=["memory", "knowledge"])


def _memory(record: MemoryRecord) -> MemoryResponse:
    return MemoryResponse.model_validate(asdict(record))


def _document(record: KnowledgeDocumentRecord) -> KnowledgeDocumentResponse:
    return KnowledgeDocumentResponse.model_validate(asdict(record))


@router.post("/memory/suggestions", response_model=MemorySuggestionResponse)
async def suggest_memory(
    payload: MemorySuggestionCreate,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
) -> MemorySuggestionResponse:
    await projects.get(payload.project_id, user_id)
    return MemorySuggestionResponse.model_validate(
        asdict(
            await service.suggest(
                user_id=user_id,
                project_id=payload.project_id,
                content=payload.content,
                scope=payload.scope,
            )
        )
    )


@router.post("/memory", response_model=MemoryResponse, status_code=status.HTTP_201_CREATED)
async def create_memory(
    payload: MemoryCreate,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
) -> MemoryResponse:
    if payload.project_id is not None:
        await projects.get(payload.project_id, user_id)
    candidate = MemoryCandidate(
        payload.memory_type,
        payload.title,
        payload.content,
        payload.source_type,
        payload.scope,
        payload.confidence,
        payload.importance,
        "retain until changed",
        "Created by the authenticated user",
        True,
    )
    record = await service.create_memory(
        user_id=user_id,
        project_id=payload.project_id,
        conversation_id=payload.conversation_id,
        candidate=candidate,
        explicit_remember=payload.explicit_remember,
    )
    if record is None:
        raise MemoryPolicyError("Memory policy kept this item session-only")
    return _memory(record)


@router.get("/memory", response_model=list[MemoryResponse])
async def list_memory(
    project_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
) -> list[MemoryResponse]:
    await projects.get(project_id, user_id)
    records = await service.list_memories(
        user_id=user_id, project_id=project_id, filters=MemorySearchFilters(project_id=project_id)
    )
    return [_memory(record) for record in records]


@router.get("/memory/{memory_id}", response_model=MemoryResponse)
async def get_memory(
    memory_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> MemoryResponse:
    return _memory(await service.get_memory(user_id=user_id, memory_id=memory_id))


@router.patch("/memory/{memory_id}", response_model=MemoryResponse)
async def edit_memory(
    memory_id: UUID,
    payload: MemoryUpdate,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> MemoryResponse:
    return _memory(
        await service.update_memory(
            user_id=user_id,
            memory_id=memory_id,
            title=payload.title,
            content=payload.content,
            reason=payload.reason,
        )
    )


@router.delete("/memory/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_memory(
    memory_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> None:
    await service.delete_memory(user_id=user_id, memory_id=memory_id)


@router.post("/memory/{memory_id}/confirm", response_model=MemoryResponse)
async def confirm_memory(
    memory_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> MemoryResponse:
    return _memory(await service.confirm(user_id=user_id, memory_id=memory_id))


@router.post("/memory/{memory_id}/pin", response_model=MemoryResponse)
async def pin_memory(
    memory_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> MemoryResponse:
    return _memory(await service.pin(user_id=user_id, memory_id=memory_id))


@router.post("/memory/{memory_id}/archive", response_model=MemoryResponse)
async def archive_memory(
    memory_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> MemoryResponse:
    return _memory(await service.archive(user_id=user_id, memory_id=memory_id))


@router.post("/memory/{memory_id}/supersede", response_model=MemoryResponse)
async def supersede_memory(
    memory_id: UUID,
    payload: MemorySupersede,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> MemoryResponse:
    return _memory(
        await service.supersede_memory(
            user_id=user_id,
            old_memory_id=memory_id,
            new_memory_id=payload.replacement_memory_id,
        )
    )


@router.get("/memory/{memory_id}/history")
async def memory_history(
    memory_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> list[dict[str, object]]:
    await service.get_memory(user_id=user_id, memory_id=memory_id)
    return [asdict(item) for item in await service.history(memory_id=memory_id, user_id=user_id)]


@router.get("/memory/{memory_id}/usage")
async def memory_usage(
    memory_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> list[dict[str, object]]:
    await service.get_memory(user_id=user_id, memory_id=memory_id)
    return [asdict(item) for item in await service.usage(memory_id=memory_id, user_id=user_id)]


@router.post("/memory/search", response_model=MemorySearchResponse)
async def search_memory(
    payload: MemorySearchRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
) -> MemorySearchResponse:
    await projects.get(payload.project_id, user_id)
    result = await service.retrieve(
        user_id=user_id,
        project_id=payload.project_id,
        query=payload.query,
        filters=MemorySearchFilters(
            project_id=payload.project_id,
            scope=payload.scope,
            memory_type=payload.memory_type,
            source_type=payload.source_type,
            statuses=tuple(payload.statuses),
            confidence_min=payload.confidence_min,
            pinned_only=payload.pinned_only,
            limit=payload.limit,
            max_tokens=payload.max_tokens,
        ),
    )
    return _search_response(result)


@router.post("/memory/export")
async def export_memory(
    payload: dict[str, UUID],
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
) -> dict[str, int]:
    project_id = payload.get("project_id")
    if project_id is None:
        raise ValueError("project_id is required")
    await projects.get(project_id, user_id)
    return await service.export_project(user_id=user_id, project_id=project_id)


@router.post("/memory/clear-project")
async def clear_project_memory(
    payload: dict[str, UUID],
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
) -> dict[str, int]:
    project_id = payload.get("project_id")
    if project_id is None:
        raise ValueError("project_id is required")
    await projects.get(project_id, user_id)
    return {"deleted_count": await service.clear_project(user_id=user_id, project_id=project_id)}


@router.get("/memory/policies", response_model=MemoryPolicyResponse)
async def get_memory_policy(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
    project_id: UUID | None = None,
) -> MemoryPolicyResponse:
    if project_id is not None:
        await projects.get(project_id, user_id)
    return MemoryPolicyResponse.model_validate(
        asdict(await service.policy(user_id=user_id, project_id=project_id))
    )


@router.patch("/memory/policies", response_model=MemoryPolicyResponse)
async def patch_memory_policy(
    payload: MemoryPolicyUpdate,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
) -> MemoryPolicyResponse:
    if payload.project_id is not None:
        await projects.get(payload.project_id, user_id)
    values = payload.model_dump(exclude_unset=True, exclude={"project_id"})
    return MemoryPolicyResponse.model_validate(
        asdict(
            await service.update_policy(
                user_id=user_id, project_id=payload.project_id, values=values
            )
        )
    )


@router.post(
    "/knowledge/documents",
    response_model=KnowledgeDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def ingest_document(
    payload: KnowledgeDocumentCreate,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
) -> KnowledgeDocumentResponse:
    await projects.get(payload.project_id, user_id)
    return _document(
        await service.ingest_document(
            user_id=user_id,
            project_id=payload.project_id,
            relative_path=payload.relative_path,
            content=payload.content.encode("utf-8"),
            media_type=payload.media_type,
            filename=payload.filename,
        )
    )


@router.get("/knowledge/documents", response_model=list[KnowledgeDocumentResponse])
async def list_documents(
    project_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
) -> list[KnowledgeDocumentResponse]:
    await projects.get(project_id, user_id)
    return [
        _document(document)
        for document in await service.list_documents(user_id=user_id, project_id=project_id)
    ]


@router.get("/knowledge/documents/{document_id}", response_model=KnowledgeDocumentResponse)
async def get_document(
    document_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> KnowledgeDocumentResponse:
    return _document(await service.get_document(user_id=user_id, document_id=document_id))


@router.delete("/knowledge/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> None:
    await service.delete_document(user_id=user_id, document_id=document_id)


@router.post("/knowledge/documents/{document_id}/reindex", response_model=KnowledgeDocumentResponse)
async def reindex_document(
    document_id: UUID,
    payload: KnowledgeReindexRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
) -> KnowledgeDocumentResponse:
    return _document(
        await service.reindex_document(
            user_id=user_id, document_id=document_id, content=payload.content.encode("utf-8")
        )
    )


@router.post("/knowledge/search", response_model=MemorySearchResponse)
async def search_knowledge(
    payload: KnowledgeSearchRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
) -> MemorySearchResponse:
    await projects.get(payload.project_id, user_id)
    result = await service.retrieve(
        user_id=user_id,
        project_id=payload.project_id,
        query=payload.query,
        filters=MemorySearchFilters(
            project_id=payload.project_id, limit=payload.limit, max_tokens=payload.max_tokens
        ),
    )
    return _search_response(result)


@router.get("/knowledge/index-status")
async def knowledge_index_status(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[MemoryService, Depends(get_memory_service)],
    projects: Annotated[ProjectService, Depends(get_project_service)],
    project_id: UUID | None = None,
) -> dict[str, int]:
    if project_id is not None:
        await projects.get(project_id, user_id)
    return await service.index_status(project_id=project_id)


def _search_response(result: RetrievalResult) -> MemorySearchResponse:
    return MemorySearchResponse(
        memories=[_memory(item) for item in result.memories],
        chunks=[
            {
                "id": item.id,
                "document_id": item.document_id,
                "chunk_index": item.chunk_index,
                "content": item.content,
                "heading_path": item.heading_path,
                "page_number": item.page_number,
                "start_line": item.start_line,
                "end_line": item.end_line,
                "token_count": item.token_count,
                "checksum": item.checksum,
                "metadata": item.metadata,
                "embedding_model": item.embedding_model,
                "embedding_dimensions": item.embedding_dimensions,
            }
            for item in result.chunks
        ],
        citations=[CitationResponse.model_validate(asdict(item)) for item in result.citations],
        candidate_count=result.candidate_count,
        selected_count=result.selected_count,
        duration_ms=result.duration_ms,
    )
