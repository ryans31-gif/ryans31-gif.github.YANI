"""Rollback contract."""

from yani_backend.application.operations.schemas import DeploymentRun, DeploymentStatus


def mark_rollback(run: DeploymentRun) -> DeploymentRun:
    if run.status is not DeploymentStatus.FAILED:
        raise ValueError("only failed deployments can be rolled back")
    run.status = DeploymentStatus.ROLLED_BACK
    return run
