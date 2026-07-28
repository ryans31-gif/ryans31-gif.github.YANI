"""Server-sent orchestration event stream."""

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from yani_backend.application.orchestration.manager import OrchestrationManager
from yani_backend.presentation.api.dependencies import (
    get_current_user_id,
    get_orchestration_manager,
)

router = APIRouter(prefix="/orchestrations", tags=["orchestration-stream"])


@router.get("/{run_id}/stream")
async def stream_orchestration(
    run_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OrchestrationManager, Depends(get_orchestration_manager)],
) -> StreamingResponse:
    async def events() -> AsyncIterator[str]:
        sent = 0
        for _ in range(100):
            current = await manager.events(run_id, user_id)
            for event in current[sent:]:
                sent += 1
                payload = json.dumps(
                    {
                        "sequence": event.sequence,
                        "event_type": event.event_type,
                        "data": event.data,
                        "created_at": event.created_at.isoformat(),
                    }
                )
                yield f"id: {event.sequence}\nevent: {event.event_type}\ndata: {payload}\n\n"
            run = await manager.get(run_id, user_id)
            if run.status.value in {"completed", "failed", "cancelled", "waiting_for_user"}:
                break
            await asyncio.sleep(0.1)

    return StreamingResponse(events(), media_type="text/event-stream")
