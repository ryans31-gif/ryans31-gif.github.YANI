"""Ordered, bounded in-memory event fan-out for SSE consumers."""

import asyncio
from collections.abc import AsyncIterator
from uuid import UUID

from yani_backend.application.execution.schemas import ExecutionEvent, ExecutionEventType

_TERMINAL = {
    ExecutionEventType.CANCELLED,
    ExecutionEventType.COMPLETED,
    ExecutionEventType.FAILED,
    ExecutionEventType.TIMEOUT,
}


class OutputStreamBroker:
    def __init__(self, *, retained_events: int = 2000) -> None:
        self._retained_events = retained_events
        self._events: dict[UUID, list[ExecutionEvent]] = {}
        self._conditions: dict[UUID, asyncio.Condition] = {}

    async def publish(self, event: ExecutionEvent) -> None:
        condition = self._conditions.setdefault(event.job_id, asyncio.Condition())
        async with condition:
            events = self._events.setdefault(event.job_id, [])
            events.append(event)
            if len(events) > self._retained_events:
                del events[: len(events) - self._retained_events]
            condition.notify_all()

    async def stream(self, job_id: UUID, *, after: int = 0) -> AsyncIterator[ExecutionEvent]:
        condition = self._conditions.setdefault(job_id, asyncio.Condition())
        cursor = after
        while True:
            async with condition:
                available = [
                    event
                    for event in self._events.get(job_id, [])
                    if event.sequence_number > cursor
                ]
                if not available:
                    await condition.wait()
                    continue
            for event in available:
                cursor = event.sequence_number
                yield event
                if event.event in _TERMINAL:
                    return

    def clear(self, job_id: UUID) -> None:
        self._events.pop(job_id, None)
        self._conditions.pop(job_id, None)
