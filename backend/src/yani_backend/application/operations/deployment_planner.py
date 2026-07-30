"""Pure deployment-plan validation helpers."""

from yani_backend.application.operations.schemas import DeploymentPlan, RiskLevel


def validate_plan(plan: DeploymentPlan) -> DeploymentPlan:
    if not plan.rollback_plan.strip():
        raise ValueError("deployment plans require a rollback plan")
    if plan.environment_id.int == 4:
        plan.risk_level = RiskLevel.HIGH
        plan.backup_required = True
    return plan
