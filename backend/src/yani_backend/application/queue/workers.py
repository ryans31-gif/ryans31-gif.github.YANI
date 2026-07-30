"""Graceful worker loop shared by the local and Redis deployment tracks."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from uuid import uuid4

from yani_backend.application.queue.manager import QueueManager
from yani_backend.application.queue.redis import RedisStreamQueue
from yani_backend.application.queue.schemas import JobEnvelope

logger = logging.getLogger(__name__)


class Worker:
    """Bounded worker loop; a failed job is isolated from the process."""

    def __init__(self, manager: QueueManager, *, interval_seconds: float = 0.2) -> None:
        self.manager = manager
        self.interval_seconds = interval_seconds
        self._stop = asyncio.Event()

    def stop(self) -> None:
        self._stop.set()

    async def run(self, *, queues: tuple[str, ...]) -> None:
        while not self._stop.is_set():
            processed = False
            for queue in queues:
                if await self.manager.run_once(queue):
                    processed = True
            if not processed:
                await asyncio.sleep(self.interval_seconds)


def register_safe_handler(
    manager: QueueManager,
    queue: str,
    handler: Callable[[JobEnvelope], Awaitable[str | None]],
) -> None:
    """Register an explicitly named handler; no arbitrary import is performed."""
    manager.register(queue, handler)


class RedisWorker:
    """At-least-once Redis Streams worker with explicit acknowledgements."""

    def __init__(self, queue: RedisStreamQueue, *, group: str = "yani-workers") -> None:
        self.queue = queue
        self.group = group
        self.consumer = uuid4().hex
        self._stop = asyncio.Event()

    def stop(self) -> None:
        self._stop.set()

    async def run(
        self,
        queues: tuple[str, ...],
        handler: Callable[[JobEnvelope], Awaitable[str | None]],
    ) -> None:
        for queue_name in queues:
            await self.queue.ensure_group(queue_name, self.group)
        while not self._stop.is_set():
            handled = False
            for queue_name in queues:
                for message_id, job in await self.queue.read_group(
                    queue_name, self.group, self.consumer
                ):
                    handled = True
                    try:
                        await asyncio.wait_for(handler(job), timeout=job.timeout_seconds)
                    except Exception as exc:
                        job.attempts += 1
                        if job.attempts <= job.max_retries:
                            await self.queue.requeue(queue_name, job)
                            await self.queue.acknowledge(queue_name, self.group, message_id)
                            logger.warning(
                                "Queue job retry scheduled",
                                extra={"queue": queue_name, "attempt": job.attempts},
                            )
                        else:
                            await self.queue.dead_letter(queue_name, job, type(exc).__name__)
                            await self.queue.acknowledge(queue_name, self.group, message_id)
                            logger.error(
                                "Queue job moved to dead-letter stream",
                                extra={"queue": queue_name},
                            )
                    else:
                        await self.queue.acknowledge(queue_name, self.group, message_id)
            if not handled:
                await asyncio.sleep(0.2)
