"""Idempotent maintenance job definitions."""

from collections.abc import Awaitable, Callable
from datetime import timedelta

from yani_backend.application.queue.scheduler import Scheduler


def register_maintenance_jobs(
    scheduler: Scheduler,
    jobs: dict[str, Callable[[], Awaitable[None]]],
) -> None:
    for name, callback in jobs.items():
        scheduler.register(name, timedelta(hours=1), callback)
