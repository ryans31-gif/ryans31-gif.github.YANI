from __future__ import annotations

import os
from uuid import uuid4

import pytest

from yani_backend.application.plugins.redis_event_bus import (
    PluginEventEnvelope,
    RedisPluginEventBus,
)


def test_plugin_event_envelope_is_versioned_and_authorized() -> None:
    event = PluginEventEnvelope(
        event_id=uuid4(),
        event_type="plugin.enabled",
        user_id=uuid4(),
        idempotency_key="event-1",
        payload={"plugin_id": "com.example.demo"},
    )
    assert event.event_version == "1"
    assert RedisPluginEventBus.authorized(event, user_id=event.user_id, project_id=None)
    assert not RedisPluginEventBus.authorized(event, user_id=uuid4(), project_id=None)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_redis_stream_round_trip_when_enabled() -> None:
    if os.getenv("YANI_RUN_REDIS_TESTS") != "1":
        pytest.skip("set YANI_RUN_REDIS_TESTS=1 with Redis and PostgreSQL available")
    from redis.asyncio import Redis

    from yani_backend.infrastructure.config import get_settings
    from yani_backend.infrastructure.database import Database

    settings = get_settings()
    database = Database(settings.database_url)
    redis = Redis.from_url(settings.plugin_redis_url or "redis://localhost:6379/0")
    bus = RedisPluginEventBus(database, redis, environment="pytest")
    event = PluginEventEnvelope(
        event_id=uuid4(),
        event_type="test.completed",
        user_id=uuid4(),
        idempotency_key=f"pytest-{uuid4()}",
    )
    await bus.enqueue(event)
    assert await bus.publish_pending() == 1
    entries = await bus.consume("pytest-workers", "worker-1", count=1, block_ms=1000)
    assert entries and entries[0][1].event_id == event.event_id
    assert await bus.acknowledge("pytest-workers", entries[0][0]) == 1
    await redis.delete(bus.stream, bus.dead_letter_stream)
    await redis.aclose()
    await database.dispose()
