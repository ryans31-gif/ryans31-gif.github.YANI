"""Approval rules for deployment plans."""

from uuid import UUID

from yani_backend.application.operations.exceptions import ProductionAccessDeniedError
from yani_backend.application.operations.schemas import DeploymentPlan


def can_approve(plan: DeploymentPlan, *, approver: UUID, is_operator: bool) -> None:
    if plan.created_by_user_id == approver:
        raise ProductionAccessDeniedError("the proposer cannot approve their own plan")
    if plan.risk_level.value in {"high", "critical"} and not is_operator:
        raise ProductionAccessDeniedError("operator approval is required")
