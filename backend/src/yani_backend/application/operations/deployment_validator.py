"""Deployment policy checks independent of deployer implementation."""

from yani_backend.application.operations.exceptions import ProductionAccessDeniedError
from yani_backend.application.operations.schemas import DeploymentPlan


def require_operator_for_production(plan: DeploymentPlan, *, is_operator: bool) -> None:
    if plan.risk_level.value == "high" and not is_operator:
        raise ProductionAccessDeniedError("high-risk deployment requires an operator")
