"""Deterministic operations, queue, storage, and observability contracts."""

from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pytest

from yani_backend.application.operations.logging import redact
from yani_backend.application.operations.manager import OperationsManager
from yani_backend.application.operations.metrics import MetricsRegistry
from yani_backend.application.operations.schemas import DeploymentPlan, Release
from yani_backend.application.queue.manager import QueueManager
from yani_backend.application.queue.scheduler import Scheduler
from yani_backend.application.queue.schemas import JobEnvelope, JobStatus
from yani_backend.application.storage.local import LocalObjectStorage


@pytest.mark.asyncio
async def test_queue_idempotency_retry_and_completion() -> None:
    manager = QueueManager()
    calls = 0

    async def handler(_job: JobEnvelope) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("safe failure")
        return "result://job"

    manager.register("tests", handler)
    job = JobEnvelope(job_type="tests", payload_reference="ref://1", idempotency_key="same")
    assert await manager.submit("general", job) is job
    assert await manager.submit("general", job) is job
    await manager.run_once("general")
    assert job.status == JobStatus.RETRYING
    await manager.run_once("general")
    assert JobStatus(job.status) == JobStatus.COMPLETED
    assert calls == 2


@pytest.mark.asyncio
async def test_local_storage_rejects_escape_and_preserves_checksum(tmp_path: Path) -> None:
    storage = LocalObjectStorage(tmp_path / "objects")
    metadata = await storage.upload("backups/one", b"safe")
    assert metadata.size_bytes == 4
    assert metadata.checksum
    assert await storage.download("backups/one") == b"safe"
    with pytest.raises(ValueError):
        await storage.download("../outside")


def test_operations_require_approval_and_backup_for_production() -> None:
    manager = OperationsManager()
    owner = uuid4()
    release = manager.create_release(
        Release(version="1.0.0", source_commit="abcdef0", created_by_user_id=owner)
    )
    production = next(
        item for item in manager.environments() if item.environment_type.value == "production"
    )
    plan = manager.create_plan(
        DeploymentPlan(
            environment_id=production.id,
            release_id=release.id,
            purpose="release",
            rollback_plan="restore previous",
            created_by_user_id=owner,
        )
    )
    with pytest.raises(Exception, match="approval"):
        manager.run(plan.id)
    manager.approve(plan.id, approver=uuid4(), is_authorized=True)
    with pytest.raises(Exception, match="backup"):
        manager.run(plan.id)


@pytest.mark.asyncio
async def test_scheduler_is_idempotent_for_due_window() -> None:
    scheduler = Scheduler()
    calls = 0

    async def callback() -> None:
        nonlocal calls
        calls += 1

    scheduler.register("maintenance", timedelta(hours=1), callback)
    await scheduler.run_due()
    await scheduler.run_due()
    assert calls == 1


def test_secret_safe_logging_and_metrics() -> None:
    assert redact({"token": "secret", "message": "Bearer abc"}) == {
        "token": "[REDACTED]",
        "message": "Bearer [REDACTED]",
    }
    metrics = MetricsRegistry()
    metrics.increment("requests")
    assert "yani_requests 1" in metrics.prometheus()
