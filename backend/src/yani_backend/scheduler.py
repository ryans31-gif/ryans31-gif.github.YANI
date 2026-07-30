"""Idempotent maintenance scheduler entry point for Track A deployments."""

import asyncio
import logging

from yani_backend.application.queue.scheduler import Scheduler
from yani_backend.infrastructure.config import get_settings


async def main() -> None:
    settings = get_settings()
    scheduler = Scheduler()
    logging.basicConfig(level=settings.log_level)
    while True:
        await scheduler.run_due()
        await asyncio.sleep(1.0)


if __name__ == "__main__":
    asyncio.run(main())
