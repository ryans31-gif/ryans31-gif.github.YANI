"""Cancellation registry shared by managers and runners."""

import asyncio
from uuid import UUID


class CancellationToken:
    def __init__(self) -> None:
        self._event = asyncio.Event()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    async def wait(self) -> None:
        await self._event.wait()

    def cancel(self) -> None:
        self._event.set()


class CancellationRegistry:
    def __init__(self) -> None:
        self._tokens: dict[UUID, CancellationToken] = {}

    def create(self, job_id: UUID) -> CancellationToken:
        token = CancellationToken()
        self._tokens[job_id] = token
        return token

    def cancel(self, job_id: UUID) -> bool:
        token = self._tokens.get(job_id)
        if token is None:
            return False
        token.cancel()
        return True

    def cancel_many(self, job_ids: tuple[UUID, ...]) -> int:
        return sum(1 for job_id in job_ids if self.cancel(job_id))

    def release(self, job_id: UUID) -> None:
        self._tokens.pop(job_id, None)
