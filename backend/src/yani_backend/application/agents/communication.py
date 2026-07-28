"""Bounded structured communication; no unrestricted agent chat loop."""

from collections import deque
from collections.abc import Iterable

from yani_backend.application.agents.schemas import AgentMessageRecord


class AgentMessageBus:
    def __init__(self, *, max_messages: int = 1000) -> None:
        self._messages: deque[AgentMessageRecord] = deque(maxlen=max_messages)

    def publish(self, message: AgentMessageRecord) -> None:
        self._messages.append(message)

    def list(self) -> tuple[AgentMessageRecord, ...]:
        return tuple(self._messages)

    def __iter__(self) -> Iterable[AgentMessageRecord]:
        return iter(self._messages)
