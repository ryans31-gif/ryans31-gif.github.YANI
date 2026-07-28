"""Bounded scheduling primitives used by the orchestration manager."""

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from typing import TypeVar

T = TypeVar("T")


class BoundedScheduler:
    def __init__(self, *, maximum_concurrent: int = 3) -> None:
        self._semaphore = asyncio.Semaphore(maximum_concurrent)

    async def run(self, jobs: Iterable[Callable[[], Awaitable[T]]]) -> tuple[T, ...]:
        async def guarded(job: Callable[[], Awaitable[T]]) -> T:
            async with self._semaphore:
                return await job()

        return tuple(await asyncio.gather(*(guarded(job) for job in jobs)))
