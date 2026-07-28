"""Server-Sent Events adapter for ordered execution output."""

import json
from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from yani_backend.application.execution.manager import ExecutionManager
from yani_backend.presentation.api.dependencies import (
    get_current_user_id,
    get_execution_manager,
)

router = APIRouter(prefix="/execution/jobs", tags=["execution streaming"])


@router.get("/{job_id}/stream")
async def stream_job(
    job_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[ExecutionManager, Depends(get_execution_manager)],
    after: Annotated[int, Query(ge=0)] = 0,
) -> StreamingResponse:
    async def events() -> AsyncIterator[str]:
        async for event in manager.stream(job_id, user_id, after=after):
            data = json.dumps(
                {
                    "job_id": str(event.job_id),
                    "sequence_number": event.sequence_number,
                    "event": event.event.value,
                    "stream": event.stream.value,
                    "content": event.content,
                    "created_at": event.created_at.isoformat(),
                }
            )
            yield f"id: {event.sequence_number}\nevent: {event.event.value}\ndata: {data}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
