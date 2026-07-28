"""Redis Streams delivery for production plugin events."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from redis.asyncio import Redis
from sqlalchemy import select

from yani_backend.infrastructure.database import Database
from yani_backend.infrastructure.database.models import PluginEventOutbox


class PluginEventEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: UUID
    event_type: str
    event_version: str = "1"
    user_id: UUID
    project_id: UUID | None = None
    idempotency_key: str
    correlation_id: str | None = None
    trace_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class RedisPluginEventBus:
    def __init__(
        self,
        database: Database,
        redis: Redis,
        *,
        environment: str = "development",
        max_attempts: int = 5,
        retention_seconds: int = 86_400,
    ) -> None:
        self.database = database
        self.redis = redis
        self.environment = environment
        self.max_attempts = max_attempts
        self.retention_seconds = retention_seconds
        self.stream = f"yani:{environment}:plugin-events"
        self.dead_letter_stream = f"{self.stream}:dead-letter"

    async def enqueue(self, event: PluginEventEnvelope) -> None:
        async with self.database.session() as session:
            existing = await session.scalar(
                select(PluginEventOutbox.id).where(
                    PluginEventOutbox.idempotency_key == event.idempotency_key
                )
            )
            if existing is not None:
                return
            session.add(
                PluginEventOutbox(
                    id=event.event_id,
                    environment=self.environment,
                    event_type=event.event_type,
                    event_version=event.event_version,
                    user_id=event.user_id,
                    project_id=event.project_id,
                    idempotency_key=event.idempotency_key,
                    payload=event.model_dump(mode="json"),
                    attempts=0,
                    created_at=datetime.now(UTC),
                    updated_at=datetime.now(UTC),
                )
            )
            await session.commit()

    async def publish_pending(self, *, limit: int = 100) -> int:
        published = 0
        async with self.database.session() as session:
            rows = (
                await session.scalars(
                    select(PluginEventOutbox)
                    .where(
                        PluginEventOutbox.environment == self.environment,
                        PluginEventOutbox.published_at.is_(None),
                        PluginEventOutbox.dead_lettered_at.is_(None),
                    )
                    .order_by(PluginEventOutbox.created_at)
                    .limit(limit)
                )
            ).all()
            for row in rows:
                envelope = PluginEventEnvelope.model_validate(row.payload)
                await self.redis.xadd(
                    self.stream,
                    {"event": envelope.model_dump_json()},
                    maxlen=10_000,
                    approximate=True,
                )
                row.published_at = datetime.now(UTC)
                row.updated_at = datetime.now(UTC)
                published += 1
            await session.commit()
        return published

    async def ensure_group(self, group: str) -> None:
        try:
            await self.redis.xgroup_create(self.stream, group, id="0", mkstream=True)
        except Exception as exc:
            if "BUSYGROUP" not in str(exc):
                raise

    async def consume(
        self, group: str, consumer: str, *, count: int = 10, block_ms: int = 1000
    ) -> list[tuple[str, PluginEventEnvelope]]:
        await self.ensure_group(group)
        records = await self.redis.xreadgroup(
            group,
            consumer,
            streams={self.stream: ">"},
            count=count,
            block=block_ms,
        )
        result: list[tuple[str, PluginEventEnvelope]] = []
        for _stream, entries in records or []:
            result.extend(self._decode_entries(entries))
        return result

    @staticmethod
    def _decode_entries(
        entries: list[tuple[Any, dict[Any, Any]]],
    ) -> list[tuple[str, PluginEventEnvelope]]:
        result: list[tuple[str, PluginEventEnvelope]] = []
        for message_id, fields in entries:
            raw = fields.get("event") or fields.get(b"event")
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8")
            if not isinstance(raw, str):
                continue
            normalized_id = (
                message_id.decode() if isinstance(message_id, bytes) else str(message_id)
            )
            result.append((normalized_id, PluginEventEnvelope.model_validate_json(raw)))
        return result

    async def recover_stuck(
        self, group: str, consumer: str, *, min_idle_ms: int = 60_000, count: int = 10
    ) -> list[tuple[str, PluginEventEnvelope]]:
        """Claim abandoned pending entries after a worker restart."""
        await self.ensure_group(group)
        pending = await self.redis.xpending_range(self.stream, group, min="-", max="+", count=count)
        message_ids = [
            item.get("message_id") or item.get(b"message_id")
            for item in pending
            if int(item.get("time_since_delivered") or item.get(b"time_since_delivered") or 0)
            >= min_idle_ms
        ]
        if not message_ids:
            return []
        claimed = await self.redis.xclaim(
            self.stream, group, consumer, min_idle_ms, message_ids
        )
        return self._decode_entries(claimed)

    async def acknowledge(self, group: str, message_id: str) -> int:
        return int(await self.redis.xack(self.stream, group, message_id))

    async def dead_letter(
        self,
        group: str,
        message_id: str,
        event: PluginEventEnvelope,
        *,
        reason: str = "retry_limit",
    ) -> None:
        await self.redis.xadd(
            self.dead_letter_stream,
            {"event": event.model_dump_json(), "group": group, "reason": reason},
            maxlen=10_000,
            approximate=True,
        )
        await self.acknowledge(group, message_id)

    async def retry_or_dead_letter(
        self,
        group: str,
        message_id: str,
        event: PluginEventEnvelope,
        *,
        reason: str,
    ) -> bool:
        """Increment the durable retry count; return false when dead-lettered."""
        async with self.database.session() as session:
            row = await session.get(PluginEventOutbox, event.event_id)
            if row is None:
                return False
            row.attempts += 1
            row.updated_at = datetime.now(UTC)
            exhausted = row.attempts >= self.max_attempts
            if exhausted:
                row.dead_lettered_at = datetime.now(UTC)
            await session.commit()
        if exhausted:
            await self.dead_letter(group, message_id, event, reason=reason)
            return False
        return True

    @staticmethod
    def authorized(event: PluginEventEnvelope, *, user_id: UUID, project_id: UUID | None) -> bool:
        return event.user_id == user_id and (
            event.project_id is None or event.project_id == project_id
        )
