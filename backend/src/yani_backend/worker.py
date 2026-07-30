"""Production worker entry point for Track A deployments."""

import asyncio
import logging

from redis.asyncio import Redis

from yani_backend.application.queue.manager import QueueManager
from yani_backend.application.queue.redis import RedisStreamQueue
from yani_backend.application.queue.schemas import JobEnvelope
from yani_backend.application.queue.workers import RedisWorker, Worker
from yani_backend.infrastructure.config import get_settings


async def main() -> None:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level)
    queues = tuple(settings.worker_queues)

    async def safe_handler(job: JobEnvelope) -> str:
        """Fail closed until a named application task handler is registered."""
        raise RuntimeError(f"no handler registered for job type {job.job_type}")

    if settings.queue_redis_url:
        redis: Redis = Redis.from_url(settings.queue_redis_url)
        try:
            queue = RedisStreamQueue(redis, environment=settings.queue_environment)
            redis_worker = RedisWorker(queue)
            await redis_worker.run(queues, safe_handler)
        finally:
            await redis.aclose()
        return

    manager = QueueManager(max_retries=settings.queue_max_retries)
    local_worker = Worker(manager)
    await local_worker.run(queues=queues)


if __name__ == "__main__":
    asyncio.run(main())
