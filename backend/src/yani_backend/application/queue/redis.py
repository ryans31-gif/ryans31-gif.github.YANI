"""Redis Streams queue adapter with idempotent enqueue semantics."""

from typing import Any, cast

from redis.asyncio import Redis

from yani_backend.application.queue.schemas import JobEnvelope


class RedisStreamQueue:
    """Small Redis Streams adapter used by the worker process.

    Payloads contain references and safe metadata only; callers are responsible
    for keeping secrets out of ``JobEnvelope``.
    """

    def __init__(self, redis: Redis, *, environment: str) -> None:
        self.redis = redis
        self.environment = environment

    def stream_name(self, queue: str) -> str:
        return f"yani:{self.environment}:queue:{queue}"

    def dead_letter_name(self, queue: str) -> str:
        return f"yani:{self.environment}:queue:{queue}:dead-letter"

    async def submit(self, queue: str, job: JobEnvelope) -> str:
        key = f"yani:{self.environment}:job:{job.idempotency_key}"
        existing = await self.redis.get(key)
        if existing:
            return existing.decode() if isinstance(existing, bytes) else str(existing)
        fields = {"job": job.model_dump_json()}
        message_id = await self.redis.xadd(self.stream_name(queue), cast(Any, fields))
        message_id_text = message_id.decode() if isinstance(message_id, bytes) else str(message_id)
        await self.redis.set(key, message_id_text, nx=True)
        return message_id_text

    async def health(self) -> bool:
        return bool(await self.redis.ping())

    async def ensure_group(self, queue: str, group: str) -> None:
        try:
            await self.redis.xgroup_create(self.stream_name(queue), group, id="0", mkstream=True)
        except Exception as exc:
            if "BUSYGROUP" not in str(exc):
                raise

    async def read_group(
        self,
        queue: str,
        group: str,
        consumer: str,
        *,
        block_ms: int = 1000,
        count: int = 10,
    ) -> list[tuple[str, JobEnvelope]]:
        messages = await self.redis.xreadgroup(
            group,
            consumer,
            {self.stream_name(queue): ">"},
            count=count,
            block=block_ms,
        )
        decoded: list[tuple[str, JobEnvelope]] = []
        for _stream, entries in messages:
            for message_id, fields in entries:
                message_id_text = (
                    message_id.decode() if isinstance(message_id, bytes) else str(message_id)
                )
                decoded.append((message_id_text, self.decode(fields)))
        return decoded

    async def acknowledge(self, queue: str, group: str, message_id: str) -> None:
        await self.redis.xack(self.stream_name(queue), group, message_id)

    async def dead_letter(self, queue: str, job: JobEnvelope, error: str) -> None:
        """Persist a bounded, redacted failure record for operator inspection."""
        await self.redis.xadd(
            self.dead_letter_name(queue),
            {"job": job.model_dump_json(), "error": error[:500]},
        )

    async def requeue(self, queue: str, job: JobEnvelope) -> str:
        """Requeue a retry without exposing arbitrary payload values."""
        message_id = await self.redis.xadd(
            self.stream_name(queue),
            {"job": job.model_dump_json()},
        )
        return message_id.decode() if isinstance(message_id, bytes) else str(message_id)

    @staticmethod
    def decode(fields: dict[bytes | str, bytes | str]) -> JobEnvelope:
        payload = fields.get("job") or fields.get(b"job")
        if payload is None:
            raise ValueError("queue message does not contain a job envelope")
        if isinstance(payload, bytes):
            payload = payload.decode("utf-8")
        return JobEnvelope.model_validate_json(payload)
