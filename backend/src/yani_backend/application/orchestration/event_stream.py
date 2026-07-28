"""Ordered bounded orchestration events."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class OrchestrationEvent:
    sequence: int
    event_type: str
    data: dict[str, Any]
    created_at: datetime


class OrchestrationEventStream:
    def __init__(self, *, max_events: int = 2000) -> None:
        self._events: list[OrchestrationEvent] = []
        self._max_events = max_events
        self._next_sequence = 1

    def emit(
        self, event_type: str, data: dict[str, Any], *, sequence: int | None = None
    ) -> OrchestrationEvent:
        selected_sequence = sequence if sequence is not None else self._next_sequence
        event = OrchestrationEvent(selected_sequence, event_type, data, datetime.now(UTC))
        self._events.append(event)
        self._next_sequence = max(self._next_sequence, selected_sequence + 1)
        if len(self._events) > self._max_events:
            self._events.pop(0)
        return event

    def seed(self, events: tuple[OrchestrationEvent, ...]) -> None:
        self._events = list(events[-self._max_events :])
        self._next_sequence = max((item.sequence for item in events), default=0) + 1

    def list(self) -> tuple[OrchestrationEvent, ...]:
        return tuple(self._events)
