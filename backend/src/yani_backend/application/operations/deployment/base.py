"""Typed deployer protocol."""

from typing import Protocol

from yani_backend.application.operations.schemas import DeploymentPlan, DeploymentRun


class Deployer(Protocol):
    async def deploy(self, plan: DeploymentPlan) -> DeploymentRun: ...

    async def rollback(self, run: DeploymentRun) -> DeploymentRun: ...
