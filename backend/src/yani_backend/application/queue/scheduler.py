"""Idempotent scheduler registry; an external scheduler may call ``run_due``."""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta


class Scheduler:
    def __init__(self) -> None:
        self._jobs: dict[str, tuple[timedelta, Callable[[], Awaitable[None]], datetime | None]] = {}

    def register(
        self, name: str, interval: timedelta, callback: Callable[[], Awaitable[None]]
    ) -> None:
        self._jobs[name] = (interval, callback, None)

    async def run_due(self, *, now: datetime | None = None) -> list[str]:
        current = now or datetime.now(UTC)
        ran: list[str] = []
        for name, (interval, callback, last_run) in list(self._jobs.items()):
            if last_run is None or current - last_run >= interval:
                await callback()
                self._jobs[name] = (interval, callback, current)
                ran.append(name)
        return ran
