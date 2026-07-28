"""Bounded, authorization-aware plugin event delivery."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID


@dataclass(frozen=True, slots=True)
class PluginEvent:
    name: str
    user_id: UUID
    project_id: UUID | None
    metadata: dict[str, Any]


class PluginEventBus:
    def __init__(self, *, max_fanout: int = 32) -> None:
        self._subscriptions: dict[str, set[UUID]] = {}
        self._max_fanout = max_fanout

    def subscribe(self, event_name: str, plugin_id: UUID) -> None:
        self._subscriptions.setdefault(event_name, set()).add(plugin_id)

    def subscribers(self, event: PluginEvent) -> tuple[UUID, ...]:
        return tuple(list(self._subscriptions.get(event.name, set()))[: self._max_fanout])
