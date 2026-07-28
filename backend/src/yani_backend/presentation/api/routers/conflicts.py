"""Conflict inspection and explicit user resolution."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from yani_backend.application.orchestration.manager import OrchestrationManager
from yani_backend.application.orchestration.schemas import ConflictRecord
from yani_backend.presentation.api.dependencies import (
    get_current_user_id,
    get_orchestration_manager,
)
from yani_backend.presentation.api.schemas.orchestration import (
    ConflictResolveRequest,
    ConflictResponse,
)

router = APIRouter(prefix="/conflicts", tags=["agent-conflicts"])


def _response(record: ConflictRecord) -> ConflictResponse:
    conflict = record.conflict
    return ConflictResponse(
        id=record.id,
        orchestration_run_id=record.orchestration_run_id,
        title=conflict.title,
        description=conflict.description,
        agents_involved=list(conflict.agents_involved),
        task_ids=list(conflict.task_ids),
        severity=conflict.severity,
        evidence=list(conflict.evidence),
        options=list(conflict.options),
        recommended_resolution=conflict.recommended_resolution,
        user_decision_required=conflict.user_decision_required,
        status=conflict.status,
        resolution=record.resolution,
        resolved_by_user_id=record.resolved_by_user_id,
        resolved_at=record.resolved_at,
    )


@router.get("", response_model=list[ConflictResponse])
async def list_conflicts(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
    run_id: UUID | None = None,
) -> list[ConflictResponse]:
    if run_id is None:
        records = [
            conflict
            for run in await manager.list(user_id)
            for conflict in await manager.conflicts(run.id, user_id)
        ]
    else:
        records = list(await manager.conflicts(run_id, user_id))
    return [_response(record) for record in records]


@router.get("/{conflict_id}", response_model=ConflictResponse)
async def get_conflict(
    conflict_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> ConflictResponse:
    for run in await manager.list(user_id):
        for record in await manager.conflicts(run.id, user_id):
            if record.id == conflict_id:
                return _response(record)
    from yani_backend.application.errors import ResourceNotFoundError

    raise ResourceNotFoundError("AgentConflict", str(conflict_id))


@router.post("/{conflict_id}/resolve", response_model=ConflictResponse)
async def resolve_conflict(
    conflict_id: UUID,
    payload: ConflictResolveRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> ConflictResponse:
    return _response(await manager.resolve_conflict(conflict_id, user_id, payload.resolution))
