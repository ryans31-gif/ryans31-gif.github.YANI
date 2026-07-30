"""Approval-gated operations manager with safe deterministic local adapters."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from yani_backend.application.operations.exceptions import (
    BackupVerificationError,
    DeploymentApprovalRequiredError,
    DeploymentHealthError,
    DeploymentNotFoundError,
    ProductionAccessDeniedError,
)
from yani_backend.application.operations.schemas import (
    ApprovalStatus,
    BackupRecordResponse,
    BackupStatus,
    DeploymentPlan,
    DeploymentRun,
    DeploymentStatus,
    EnvironmentResponse,
    EnvironmentType,
    IncidentResponse,
    IncidentStatus,
    Release,
    RiskLevel,
)


class OperationsManager:
    """Core policy boundary. Real deployers can be injected behind this API."""

    def __init__(self, *, strategy: str = "rolling") -> None:
        self.strategy = strategy
        self._environments: dict[UUID, EnvironmentResponse] = {}
        self._releases: dict[UUID, Release] = {}
        self._plans: dict[UUID, DeploymentPlan] = {}
        self._runs: dict[UUID, DeploymentRun] = {}
        self._backups: dict[UUID, BackupRecordResponse] = {}
        self._incidents: dict[UUID, IncidentResponse] = {}
        self._seed_environments()

    def _seed_environments(self) -> None:
        for kind in EnvironmentType:
            environment = EnvironmentResponse(
                id=UUID(int=len(self._environments) + 1),
                name=kind.value,
                environment_type=kind,
                provider="docker-compose" if kind is not EnvironmentType.PRODUCTION else "external",
                region=None,
                status="ready",
                configuration_reference=f"YANI_{kind.value.upper()}_CONFIG",
            )
            self._environments[environment.id] = environment

    def environments(self) -> list[EnvironmentResponse]:
        return list(self._environments.values())

    def environment(self, environment_id: UUID) -> EnvironmentResponse:
        try:
            return self._environments[environment_id]
        except KeyError as exc:
            raise DeploymentNotFoundError("environment not found") from exc

    def releases(self) -> list[Release]:
        return list(self._releases.values())

    def release(self, release_id: UUID) -> Release:
        try:
            return self._releases[release_id]
        except KeyError as exc:
            raise DeploymentNotFoundError("release not found") from exc

    def create_release(self, release: Release) -> Release:
        self._releases[release.id] = release
        return release

    def create_plan(self, plan: DeploymentPlan) -> DeploymentPlan:
        environment = self.environment(plan.environment_id)
        if environment.environment_type is EnvironmentType.PRODUCTION:
            plan.risk_level = RiskLevel.HIGH
            plan.backup_required = True
            plan.approval_status = ApprovalStatus.PENDING
        self._plans[plan.id] = plan
        return plan

    def plan(self, plan_id: UUID) -> DeploymentPlan:
        try:
            return self._plans[plan_id]
        except KeyError as exc:
            raise DeploymentNotFoundError("deployment plan not found") from exc

    def approve(self, plan_id: UUID, *, approver: UUID, is_authorized: bool) -> DeploymentPlan:
        plan = self.plan(plan_id)
        environment = self.environment(plan.environment_id)
        if environment.environment_type is EnvironmentType.PRODUCTION and not is_authorized:
            raise ProductionAccessDeniedError(
                "production deployment approval requires an authorized role"
            )
        if (
            environment.environment_type is EnvironmentType.PRODUCTION
            and plan.created_by_user_id == approver
        ):
            raise ProductionAccessDeniedError(
                "the proposing user cannot approve a production deployment"
            )
        plan.approval_status = ApprovalStatus.APPROVED
        plan.updated_at = datetime.now(UTC)
        return plan

    def reject(self, plan_id: UUID, *, reason: str) -> DeploymentPlan:
        plan = self.plan(plan_id)
        plan.approval_status = ApprovalStatus.REJECTED
        plan.configuration_changes.append(f"rejected: {reason[:300]}")
        plan.updated_at = datetime.now(UTC)
        return plan

    def run(self, plan_id: UUID, *, force_unhealthy: bool = False) -> DeploymentRun:
        plan = self.plan(plan_id)
        environment = self.environment(plan.environment_id)
        if plan.approval_status is not ApprovalStatus.APPROVED:
            raise DeploymentApprovalRequiredError(
                "deployment approval is required before execution"
            )
        if environment.environment_type is EnvironmentType.PRODUCTION and plan.backup_required:
            verified = {BackupStatus.VERIFIED, BackupStatus.RESTORE_TESTED}
            if not any(
                item.environment_id == environment.id and item.status in verified
                for item in self._backups.values()
            ):
                raise DeploymentApprovalRequiredError(
                    "a verified pre-deployment backup is required"
                )
        now = datetime.now(UTC)
        run = DeploymentRun(
            deployment_plan_id=plan.id,
            status=DeploymentStatus.RUNNING,
            started_at=now,
            events=[{"event": "deployment_started", "at": now.isoformat()}],
        )
        self._runs[run.id] = run
        if force_unhealthy:
            run.status = DeploymentStatus.FAILED
            run.health_check_status = "failed"
            run.failure_reason = "readiness check failed"
            run.completed_at = datetime.now(UTC)
            raise DeploymentHealthError(run.failure_reason)
        run.status = DeploymentStatus.COMPLETED
        run.health_check_status = "healthy"
        run.resulting_release_id = plan.release_id
        run.completed_at = datetime.now(UTC)
        run.events.append({"event": "deployment_completed", "at": run.completed_at.isoformat()})
        return run

    def run_detail(self, run_id: UUID) -> DeploymentRun:
        try:
            return self._runs[run_id]
        except KeyError as exc:
            raise DeploymentNotFoundError("deployment run not found") from exc

    def cancel(self, run_id: UUID) -> DeploymentRun:
        run = self.run_detail(run_id)
        terminal = {
            DeploymentStatus.COMPLETED,
            DeploymentStatus.FAILED,
            DeploymentStatus.ROLLED_BACK,
        }
        if run.status in terminal:
            return run
        run.status = DeploymentStatus.CANCELLED
        run.completed_at = datetime.now(UTC)
        return run

    def rollback(self, run_id: UUID) -> DeploymentRun:
        run = self.run_detail(run_id)
        if run.status is not DeploymentStatus.FAILED:
            raise DeploymentHealthError("rollback is only available after a failed deployment")
        run.status = DeploymentStatus.ROLLED_BACK
        run.events.append({"event": "rollback_completed", "at": datetime.now(UTC).isoformat()})
        return run

    def create_backup(
        self,
        environment_id: UUID,
        *,
        backup_type: str,
        checksum: str,
        kms_key_reference: str | None = None,
        source_release_id: UUID | None = None,
        migration_revision: str | None = None,
        retention_days: int = 30,
    ) -> BackupRecordResponse:
        self.environment(environment_id)
        now = datetime.now(UTC)
        record = BackupRecordResponse(
            environment_id=environment_id,
            backup_type=backup_type,
            storage_reference=f"backup://{environment_id}/{now.strftime('%Y%m%dT%H%M%SZ')}",
            checksum=checksum,
            encrypted=True,
            status=BackupStatus.CREATED,
            started_at=now,
            completed_at=now,
            expires_at=now + timedelta(days=retention_days),
            kms_key_reference=kms_key_reference,
            source_release_id=source_release_id,
            migration_revision=migration_revision,
            retention_days=retention_days,
        )
        self._backups[record.id] = record
        return record

    def backups(self) -> list[BackupRecordResponse]:
        return list(self._backups.values())

    def verify_backup(self, backup_id: UUID, *, checksum: str) -> BackupRecordResponse:
        try:
            record = self._backups[backup_id]
        except KeyError as exc:
            raise DeploymentNotFoundError("backup not found") from exc
        if record.checksum != checksum:
            record.status = BackupStatus.FAILED
            record.failure_reason = "checksum mismatch"
            raise BackupVerificationError(record.failure_reason)
        record.status = BackupStatus.VERIFIED
        record.verified_at = datetime.now(UTC)
        return record

    def restore_test(self, backup_id: UUID) -> BackupRecordResponse:
        try:
            record = self._backups[backup_id]
        except KeyError as exc:
            raise DeploymentNotFoundError("backup not found") from exc
        if record.status is not BackupStatus.VERIFIED:
            raise BackupVerificationError("backup must be verified before restore testing")
        record.status = BackupStatus.RESTORE_TESTED
        return record

    def incidents(self) -> list[IncidentResponse]:
        return list(self._incidents.values())

    def open_incident(self, incident: IncidentResponse) -> IncidentResponse:
        self._incidents[incident.id] = incident
        return incident

    def metrics_summary(self) -> dict[str, Any]:
        return {
            "deployments": {"plans": len(self._plans), "runs": len(self._runs)},
            "backups": {
                "total": len(self._backups),
                "verified": sum(
                    item.status in {BackupStatus.VERIFIED, BackupStatus.RESTORE_TESTED}
                    for item in self._backups.values()
                ),
            },
            "incidents": {
                "open": sum(
                    item.status is not IncidentStatus.RESOLVED for item in self._incidents.values()
                )
            },
        }
