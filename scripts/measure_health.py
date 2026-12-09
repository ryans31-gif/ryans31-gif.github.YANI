"""Measure a bounded in-process health endpoint benchmark for certification."""

from __future__ import annotations

import asyncio
import statistics
import time

import httpx

from yani_backend.bootstrap import create_app
from yani_backend.infrastructure.config import Settings


class StubDatabase:
    async def ping(self) -> None:
        return None

    async def dispose(self) -> None:
        return None


async def main() -> None:
    app = create_app(
        settings=Settings(app_env="test", docs_enabled=False, cors_origins=[]),
        database=StubDatabase(),
    )
    samples: list[float] = []
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://certification"
        ) as client:
            for _ in range(100):
                started = time.perf_counter()
                response = await client.get("/api/v1/health")
                response.raise_for_status()
                samples.append((time.perf_counter() - started) * 1000)
    samples.sort()
    print(
        {
            "requests": len(samples),
            "p50_ms": round(statistics.median(samples), 3),
            "p95_ms": round(samples[94], 3),
            "p99_ms": round(samples[98], 3),
            "max_ms": round(max(samples), 3),
            "target_p95_ms": 250,
        }
    )


if __name__ == "__main__":
    asyncio.run(main())
