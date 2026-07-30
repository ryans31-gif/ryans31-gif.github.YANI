"""Queue abstraction with deterministic mock execution for tests and local runs."""

from collections import defaultdict
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

from yani_backend.application.queue.schemas import JobEnvelope, JobStatus

JobHandler = Callable[[JobEnvelope], Awaitable[str | None]]


class InMemoryQueue:
    def __init__(self, *, max_concurrency: int = 2) -> None:
        self.max_concurrency = max_concurrency
        self._jobs: dict[str, JobEnvelope] = {}
        self._idempotency: dict[str, str] = {}
        self._queues: defaultdict[str, list[str]] = defaultdict(list)

    async def submit(self, queue: str, job: JobEnvelope) -> JobEnvelope:
        existing_id = self._idempotency.get(job.idempotency_key)
        if existing_id is not None:
            return self._jobs[existing_id]
        job.created_at = datetime.now(UTC)
        job.updated_at = job.created_at
        self._jobs[str(job.id)] = job
        self._idempotency[job.idempotency_key] = str(job.id)
        self._queues[queue].append(str(job.id))
        return job

    def get(self, job_id: str) -> JobEnvelope | None:
        return self._jobs.get(job_id)

    def queued(self, queue: str) -> list[JobEnvelope]:
        return [
            self._jobs[item]
            for item in self._queues[queue]
            if self._jobs[item].status in {JobStatus.QUEUED, JobStatus.RETRYING}
        ]

    async def cancel(self, job_id: str) -> JobEnvelope | None:
        job = self._jobs.get(job_id)
        cancellable = {JobStatus.QUEUED, JobStatus.RUNNING, JobStatus.RETRYING}
        if job is not None and job.status in cancellable:
            job.status = JobStatus.CANCELLED
            job.updated_at = datetime.now(UTC)
        return job

    def depth(self) -> dict[str, int]:
        return {name: len(self.queued(name)) for name in self._queues}


class QueueManager:
    def __init__(self, queue: InMemoryQueue | None = None, *, max_retries: int = 3) -> None:
        self.queue = queue or InMemoryQueue()
        self.max_retries = max_retries
        self.handlers: dict[str, JobHandler] = {}

    def register(self, job_type: str, handler: JobHandler) -> None:
        self.handlers[job_type] = handler

    async def submit(self, queue_name: str, job: JobEnvelope) -> JobEnvelope:
        return await self.queue.submit(queue_name, job)

    async def run_once(self, queue_name: str) -> JobEnvelope | None:
        queued = self.queue.queued(queue_name)
        if not queued:
            return None
        job = queued[0]
        handler = self.handlers.get(job.job_type)
        if handler is None:
            job.status = JobStatus.FAILED
            job.safe_error = "no handler registered"
            return job
        job.status = JobStatus.RUNNING
        job.attempts += 1
        job.updated_at = datetime.now(UTC)
        try:
            job.result_reference = await handler(job)
            job.status = JobStatus.COMPLETED
            job.progress = 1
        except Exception as exc:
            job.safe_error = type(exc).__name__
            if job.attempts <= min(job.max_retries, self.max_retries):
                job.status = JobStatus.RETRYING
            else:
                job.status = JobStatus.FAILED
        job.updated_at = datetime.now(UTC)
        return job

    def health(self) -> dict[str, Any]:
        return {"status": "ready", "queues": self.queue.depth(), "handlers": len(self.handlers)}
