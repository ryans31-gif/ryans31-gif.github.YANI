"""Queue protocol."""

from typing import Protocol

from yani_backend.application.queue.schemas import JobEnvelope


class Queue(Protocol):
    async def submit(self, queue: str, job: JobEnvelope) -> JobEnvelope: ...

    async def cancel(self, job_id: str) -> JobEnvelope | None: ...
