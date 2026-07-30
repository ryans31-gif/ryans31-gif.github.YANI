"""Approval-gated deployment and operations endpoints.

The first deployment adapter is deliberately deterministic and local.  It keeps
the API contract stable while real deployers, queues, and cloud providers are
selected by environment configuration.
"""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from yani_backend.application.operations.exceptions import DeploymentNotFoundError
from yani_backend.application.operations.manager import OperationsManager
from yani_backend.application.operations.schemas import (
    BackupRecordResponse,
    DeploymentPlan,
    DeploymentRun,
    EnvironmentResponse,
    IncidentResponse,
    Release,
)
from yani_backend.application.security import AuthPrincipal
from yani_backend.infrastructure.database.repositories.operations import (
    SQLAlchemyOperationsRepository,
)
from yani_backend.presentation.api.dependencies import (
    get_current_principal,
    get_current_user_id,
    get_operations_manager,
    get_operations_repository,
)

router = APIRouter(tags=["operations"])


class PlanRequest(BaseModel):
    environment_id: UUID
    release_id: UUID
    purpose: str = Field(min_length=1, max_length=500)
    services_affected: list[str] = Field(default_factory=list)
    configuration_changes: list[str] = Field(default_factory=list)
    secret_references: list[str] = Field(default_factory=list)
    migrations: list[str] = Field(default_factory=list)
    infrastructure_changes: list[str] = Field(default_factory=list)
    expected_downtime_seconds: int = Field(default=0, ge=0)
    strategy: str = "rolling"
    rollback_plan: str = Field(min_length=1, max_length=1000)
    backup_required: bool = True


class ReleaseRequest(BaseModel):
    version: str = Field(min_length=1, max_length=80)
    source_commit: str = Field(min_length=7, max_length=80)
    container_images: dict[str, str] = Field(default_factory=dict)
    release_notes: str = ""
    migration_summary: str = ""
    checksums: dict[str, str] = Field(default_factory=dict)


class ApprovalRequest(BaseModel):
    comments: str = Field(default="", max_length=1000)


class RejectRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)


class BackupRequest(BaseModel):
    environment_id: UUID
    backup_type: str = Field(default="database", min_length=1, max_length=50)
    checksum: str = Field(min_length=8, max_length=128)
    kms_key_reference: str | None = Field(default=None, max_length=500)
    source_release_id: UUID | None = None
    migration_revision: str | None = Field(default=None, max_length=80)
    retention_days: int = Field(default=30, ge=1, le=3650)


class VerifyBackupRequest(BaseModel):
    checksum: str = Field(min_length=8, max_length=128)


def _owns(principal: AuthPrincipal, owner_id: UUID) -> None:
    if principal.subject != str(owner_id):
        from yani_backend.application.operations.exceptions import ProductionAccessDeniedError

        raise ProductionAccessDeniedError("the resource belongs to another user")


def _is_operator(principal: AuthPrincipal) -> bool:
    return bool(principal.roles.intersection({"admin", "operator", "ops"}))


@router.get("/operations/environments", response_model=list[EnvironmentResponse])
async def environments(
    _principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
) -> list[EnvironmentResponse]:
    return manager.environments()


@router.get("/operations/environments/{environment_id}", response_model=EnvironmentResponse)
async def environment(
    environment_id: UUID,
    _principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
) -> EnvironmentResponse:
    return manager.environment(environment_id)


@router.get("/releases", response_model=list[Release])
async def releases(
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    repository: Annotated[SQLAlchemyOperationsRepository, Depends(get_operations_repository)],
) -> list[Release]:
    return list(await repository.list_releases(owner_id=UUID(principal.subject)))


@router.post("/releases", response_model=Release, status_code=201)
async def create_release(
    payload: ReleaseRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
    repository: Annotated[SQLAlchemyOperationsRepository, Depends(get_operations_repository)],
) -> Release:
    release = manager.create_release(Release(**payload.model_dump(), created_by_user_id=user_id))
    await repository.save_release(release)
    return release


@router.get("/releases/{release_id}", response_model=Release)
async def release(
    release_id: UUID,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
    repository: Annotated[SQLAlchemyOperationsRepository, Depends(get_operations_repository)],
) -> Release:
    owner_id = UUID(principal.subject)
    result = await repository.get_release(release_id, owner_id=owner_id)
    if result is not None:
        return result
    result = manager.release(release_id)
    _owns(principal, result.created_by_user_id)
    return result


@router.post("/deployments/plans", response_model=DeploymentPlan, status_code=201)
async def create_plan(
    payload: PlanRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
    repository: Annotated[SQLAlchemyOperationsRepository, Depends(get_operations_repository)],
) -> DeploymentPlan:
    await repository.save_environment(manager.environment(payload.environment_id))
    plan = manager.create_plan(DeploymentPlan(**payload.model_dump(), created_by_user_id=user_id))
    await repository.save_plan(plan)
    return plan


@router.get("/deployments/plans/{plan_id}", response_model=DeploymentPlan)
async def plan(
    plan_id: UUID,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
    repository: Annotated[SQLAlchemyOperationsRepository, Depends(get_operations_repository)],
) -> DeploymentPlan:
    result = await repository.get_plan(plan_id, owner_id=UUID(principal.subject))
    if result is None:
        result = manager.plan(plan_id)
    _owns(principal, result.created_by_user_id)
    return result


@router.post("/deployments/plans/{plan_id}/approve", response_model=DeploymentPlan)
async def approve_plan(
    plan_id: UUID,
    payload: ApprovalRequest,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
    repository: Annotated[SQLAlchemyOperationsRepository, Depends(get_operations_repository)],
) -> DeploymentPlan:
    plan = manager.plan(plan_id)
    _owns(principal, plan.created_by_user_id)
    result = manager.approve(plan_id, approver=user_id, is_authorized=_is_operator(principal))
    await repository.save_plan(result)
    await repository.save_approval(
        plan_id, user_id=user_id, decision="approved", comments=payload.comments
    )
    return result


@router.post("/deployments/plans/{plan_id}/reject", response_model=DeploymentPlan)
async def reject_plan(
    plan_id: UUID,
    payload: RejectRequest,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
    repository: Annotated[SQLAlchemyOperationsRepository, Depends(get_operations_repository)],
) -> DeploymentPlan:
    plan = manager.plan(plan_id)
    _owns(principal, plan.created_by_user_id)
    result = manager.reject(plan_id, reason=payload.reason)
    await repository.save_plan(result)
    await repository.save_approval(
        plan_id, user_id=UUID(principal.subject), decision="rejected", comments=payload.reason
    )
    return result


@router.post("/deployments/plans/{plan_id}/schedule", response_model=DeploymentPlan)
async def schedule_plan(
    plan_id: UUID,
    scheduled_for: datetime,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
    repository: Annotated[SQLAlchemyOperationsRepository, Depends(get_operations_repository)],
) -> DeploymentPlan:
    plan = manager.plan(plan_id)
    _owns(principal, plan.created_by_user_id)
    plan.scheduled_for = scheduled_for
    await repository.save_plan(plan)
    return plan


@router.post("/deployments/plans/{plan_id}/run", response_model=DeploymentRun)
async def run_plan(
    plan_id: UUID,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
    repository: Annotated[SQLAlchemyOperationsRepository, Depends(get_operations_repository)],
) -> DeploymentRun:
    plan = manager.plan(plan_id)
    _owns(principal, plan.created_by_user_id)
    is_production = manager.environment(plan.environment_id).environment_type.value == "production"
    if is_production and not _is_operator(principal):
        from yani_backend.application.operations.exceptions import ProductionAccessDeniedError

        raise ProductionAccessDeniedError("production deployment requires an operator role")
    result = manager.run(plan_id)
    await repository.save_run(result)
    return result


@router.get("/deployments/runs/{run_id}", response_model=DeploymentRun)
async def run_detail(
    run_id: UUID,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
    repository: Annotated[SQLAlchemyOperationsRepository, Depends(get_operations_repository)],
) -> DeploymentRun:
    try:
        result = manager.run_detail(run_id)
    except DeploymentNotFoundError:
        persisted = await repository.get_run(run_id)
        if persisted is None:
            raise DeploymentNotFoundError("deployment run not found") from None
        result = persisted
    plan = await repository.get_plan(result.deployment_plan_id, owner_id=UUID(principal.subject))
    if plan is None:
        plan = manager.plan(result.deployment_plan_id)
    _owns(principal, plan.created_by_user_id)
    return result


@router.post("/deployments/runs/{run_id}/cancel", response_model=DeploymentRun)
async def cancel_run(
    run_id: UUID,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
    repository: Annotated[SQLAlchemyOperationsRepository, Depends(get_operations_repository)],
) -> DeploymentRun:
    result = manager.run_detail(run_id)
    _owns(principal, manager.plan(result.deployment_plan_id).created_by_user_id)
    result = manager.cancel(run_id)
    await repository.save_run(result)
    return result


@router.post("/deployments/runs/{run_id}/rollback", response_model=DeploymentRun)
async def rollback_run(
    run_id: UUID,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
    repository: Annotated[SQLAlchemyOperationsRepository, Depends(get_operations_repository)],
) -> DeploymentRun:
    result = manager.run_detail(run_id)
    _owns(principal, manager.plan(result.deployment_plan_id).created_by_user_id)
    if not _is_operator(principal):
        from yani_backend.application.operations.exceptions import ProductionAccessDeniedError

        raise ProductionAccessDeniedError("rollback requires an operator role")
    result = manager.rollback(run_id)
    await repository.save_run(result)
    return result


@router.get("/operations/health")
async def operations_health(
    _principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
) -> dict[str, object]:
    return {"status": "ok", "strategy": manager.strategy, "components": {"operations": "healthy"}}


@router.get("/operations/metrics-summary")
async def metrics_summary(
    _principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
) -> dict[str, object]:
    return manager.metrics_summary()


@router.get("/metrics", include_in_schema=False, response_class=PlainTextResponse)
async def prometheus_metrics(
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
) -> PlainTextResponse:
    summary = manager.metrics_summary()
    lines = [
        f"yani_deployment_plans {summary['deployments']['plans']}",
        f"yani_deployment_runs {summary['deployments']['runs']}",
        f"yani_backups_total {summary['backups']['total']}",
        f"yani_backups_verified {summary['backups']['verified']}",
        f"yani_incidents_open {summary['incidents']['open']}",
    ]
    return PlainTextResponse("\n".join(lines) + "\n")


@router.get("/operations/incidents", response_model=list[IncidentResponse])
async def incidents(
    _principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
) -> list[IncidentResponse]:
    return manager.incidents()


@router.post("/backups", response_model=BackupRecordResponse, status_code=201)
async def create_backup(
    payload: BackupRequest,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
    repository: Annotated[SQLAlchemyOperationsRepository, Depends(get_operations_repository)],
) -> BackupRecordResponse:
    if not _is_operator(principal):
        from yani_backend.application.operations.exceptions import ProductionAccessDeniedError

        raise ProductionAccessDeniedError("backup operations require an operator role")
    await repository.save_environment(manager.environment(payload.environment_id))
    record = manager.create_backup(
        payload.environment_id,
        backup_type=payload.backup_type,
        checksum=payload.checksum,
        kms_key_reference=payload.kms_key_reference,
        source_release_id=payload.source_release_id,
        migration_revision=payload.migration_revision,
        retention_days=payload.retention_days,
    )
    return await repository.save_backup(record)


@router.get("/backups", response_model=list[BackupRecordResponse])
async def backups(
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
    repository: Annotated[SQLAlchemyOperationsRepository, Depends(get_operations_repository)],
) -> list[BackupRecordResponse]:
    if not _is_operator(principal):
        from yani_backend.application.operations.exceptions import ProductionAccessDeniedError

        raise ProductionAccessDeniedError("backup history requires an operator role")
    persisted = list(await repository.list_backups())
    return persisted or manager.backups()


@router.post("/backups/{backup_id}/verify", response_model=BackupRecordResponse)
async def verify_backup(
    backup_id: UUID,
    payload: VerifyBackupRequest,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
    repository: Annotated[SQLAlchemyOperationsRepository, Depends(get_operations_repository)],
) -> BackupRecordResponse:
    if not _is_operator(principal):
        from yani_backend.application.operations.exceptions import ProductionAccessDeniedError

        raise ProductionAccessDeniedError("backup verification requires an operator role")
    record = manager.verify_backup(backup_id, checksum=payload.checksum)
    return await repository.save_backup(record)


@router.post("/backups/{backup_id}/restore-test", response_model=BackupRecordResponse)
async def restore_test(
    backup_id: UUID,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    manager: Annotated[OperationsManager, Depends(get_operations_manager)],
    repository: Annotated[SQLAlchemyOperationsRepository, Depends(get_operations_repository)],
) -> BackupRecordResponse:
    if not _is_operator(principal):
        from yani_backend.application.operations.exceptions import ProductionAccessDeniedError

        raise ProductionAccessDeniedError("restore tests require an operator role")
    record = manager.restore_test(backup_id)
    return await repository.save_backup(record)
