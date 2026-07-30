"""Deterministic deployer for tests."""

from datetime import UTC, datetime

from yani_backend.application.operations.schemas import (
    DeploymentPlan,
    DeploymentRun,
    DeploymentStatus,
)


class MockDeployer:
    async def deploy(self, plan: DeploymentPlan) -> DeploymentRun:
        now = datetime.now(UTC)
        return DeploymentRun(
            deployment_plan_id=plan.id,
            status=DeploymentStatus.COMPLETED,
            started_at=now,
            completed_at=now,
            health_check_status="healthy",
            resulting_release_id=plan.release_id,
        )

    async def rollback(self, run: DeploymentRun) -> DeploymentRun:
        run.status = DeploymentStatus.ROLLED_BACK
        return run
