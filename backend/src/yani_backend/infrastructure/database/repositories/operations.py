"""Persistent operations adapter used by deployment services.

The deterministic manager remains useful for unit tests; production callers can
use this repository to persist release, plan, run, and backup records.
"""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select

from yani_backend.application.operations.schemas import (
    ApprovalStatus,
    BackupRecordResponse,
    BackupStatus,
    DeploymentPlan,
    DeploymentRun,
    DeploymentStatus,
    EnvironmentResponse,
    Release,
    RiskLevel,
)
from yani_backend.infrastructure.database import Database
from yani_backend.infrastructure.database.models import (
    BackupRecord as BackupRecordModel,
)
from yani_backend.infrastructure.database.models import (
    DeploymentApproval as DeploymentApprovalModel,
)
from yani_backend.infrastructure.database.models import (
    DeploymentEnvironment as DeploymentEnvironmentModel,
)
from yani_backend.infrastructure.database.models import (
    DeploymentPlan as DeploymentPlanModel,
)
from yani_backend.infrastructure.database.models import (
    DeploymentRun as DeploymentRunModel,
)
from yani_backend.infrastructure.database.models import (
    Release as ReleaseModel,
)


class SQLAlchemyOperationsRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def save_release(self, release: Release) -> Release:
        if release.created_at is None:
            release.created_at = datetime.now(UTC)
        model = ReleaseModel(
            id=release.id,
            version=release.version,
            source_commit=release.source_commit,
            container_images=release.container_images,
            release_notes=release.release_notes,
            migration_summary=release.migration_summary,
            checksums=release.checksums,
            status=release.status,
            created_by_user_id=release.created_by_user_id,
            created_at=release.created_at,
        )
        async with self._database.session() as session:
            session.add(model)
            await session.commit()
        return release

    async def save_environment(self, environment: EnvironmentResponse) -> EnvironmentResponse:
        async with self._database.session() as session:
            model = await session.get(DeploymentEnvironmentModel, environment.id)
            if model is None:
                model = DeploymentEnvironmentModel(
                    id=environment.id,
                    name=environment.name,
                    environment_type=environment.environment_type.value,
                    provider=environment.provider,
                    region=environment.region,
                    status=environment.status,
                    configuration_reference=environment.configuration_reference,
                )
                session.add(model)
            await session.commit()
        return environment

    async def list_releases(self, *, owner_id: UUID | None = None) -> tuple[Release, ...]:
        async with self._database.session() as session:
            statement = select(ReleaseModel).order_by(ReleaseModel.created_at.desc())
            if owner_id is not None:
                statement = statement.where(ReleaseModel.created_by_user_id == owner_id)
            models = (await session.scalars(statement)).all()
        return tuple(
            Release(
                id=model.id,
                version=model.version,
                source_commit=model.source_commit,
                container_images=model.container_images,
                release_notes=model.release_notes,
                migration_summary=model.migration_summary,
                checksums=model.checksums,
                status=model.status,
                created_by_user_id=model.created_by_user_id,
                created_at=model.created_at,
            )
            for model in models
        )

    async def get_release(
        self, release_id: UUID, *, owner_id: UUID | None = None
    ) -> Release | None:
        async with self._database.session() as session:
            statement = select(ReleaseModel).where(ReleaseModel.id == release_id)
            if owner_id is not None:
                statement = statement.where(ReleaseModel.created_by_user_id == owner_id)
            model = (await session.scalars(statement)).first()
        if model is None:
            return None
        return Release(
            id=model.id,
            version=model.version,
            source_commit=model.source_commit,
            container_images=model.container_images,
            release_notes=model.release_notes,
            migration_summary=model.migration_summary,
            checksums=model.checksums,
            status=model.status,
            created_by_user_id=model.created_by_user_id,
            created_at=model.created_at,
        )

    async def save_plan(self, plan: DeploymentPlan) -> DeploymentPlan:
        created_at = plan.created_at or datetime.now(UTC)
        updated_at = plan.updated_at or created_at
        async with self._database.session() as session:
            model = await session.get(DeploymentPlanModel, plan.id)
            if model is None:
                model = DeploymentPlanModel(id=plan.id, created_at=created_at)
                session.add(model)
            model.environment_id = plan.environment_id
            model.release_id = plan.release_id
            model.purpose = plan.purpose
            model.services_affected = plan.services_affected
            model.configuration_changes = plan.configuration_changes
            model.secret_references = plan.secret_references
            model.migrations = plan.migrations
            model.infrastructure_changes = plan.infrastructure_changes
            model.expected_downtime_seconds = plan.expected_downtime_seconds
            model.risk_level = plan.risk_level.value
            model.strategy = plan.strategy
            model.rollback_plan = plan.rollback_plan
            model.backup_required = plan.backup_required
            model.approval_status = plan.approval_status.value
            model.scheduled_for = plan.scheduled_for
            model.created_by_user_id = plan.created_by_user_id
            model.updated_at = updated_at
            await session.commit()
        plan.created_at = created_at
        plan.updated_at = updated_at
        return plan

    async def get_plan(
        self, plan_id: UUID, *, owner_id: UUID | None = None
    ) -> DeploymentPlan | None:
        async with self._database.session() as session:
            statement = select(DeploymentPlanModel).where(DeploymentPlanModel.id == plan_id)
            if owner_id is not None:
                statement = statement.where(DeploymentPlanModel.created_by_user_id == owner_id)
            model = (await session.scalars(statement)).first()
        if model is None:
            return None
        return DeploymentPlan(
            id=model.id,
            environment_id=model.environment_id,
            release_id=model.release_id,
            purpose=model.purpose,
            services_affected=model.services_affected,
            configuration_changes=model.configuration_changes,
            secret_references=model.secret_references,
            migrations=model.migrations,
            infrastructure_changes=model.infrastructure_changes,
            expected_downtime_seconds=model.expected_downtime_seconds,
            risk_level=RiskLevel(model.risk_level),
            strategy=model.strategy,
            rollback_plan=model.rollback_plan,
            backup_required=model.backup_required,
            approval_status=ApprovalStatus(model.approval_status),
            scheduled_for=model.scheduled_for,
            created_by_user_id=model.created_by_user_id,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    async def save_approval(
        self, plan_id: UUID, *, user_id: UUID, decision: str, comments: str = ""
    ) -> None:
        async with self._database.session() as session:
            session.add(
                DeploymentApprovalModel(
                    deployment_plan_id=plan_id,
                    user_id=user_id,
                    decision=decision,
                    comments=comments,
                    created_at=datetime.now(UTC),
                )
            )
            await session.commit()

    async def save_run(self, run: DeploymentRun) -> DeploymentRun:
        now = datetime.now(UTC)
        async with self._database.session() as session:
            model = await session.get(DeploymentRunModel, run.id)
            if model is None:
                model = DeploymentRunModel(
                    id=run.id,
                    deployment_plan_id=run.deployment_plan_id,
                    created_at=now,
                    updated_at=now,
                )
                session.add(model)
            model.status = run.status.value
            model.started_at = run.started_at
            model.completed_at = run.completed_at
            model.failure_reason = run.failure_reason
            model.previous_release_id = run.previous_release_id
            model.resulting_release_id = run.resulting_release_id
            model.health_check_status = run.health_check_status
            model.rollback_run_id = run.rollback_run_id
            model.events = run.events
            model.updated_at = now
            await session.commit()
        return run

    async def get_run(self, run_id: UUID) -> DeploymentRun | None:
        async with self._database.session() as session:
            model = await session.get(DeploymentRunModel, run_id)
        if model is None:
            return None
        return DeploymentRun(
            id=model.id,
            deployment_plan_id=model.deployment_plan_id,
            status=DeploymentStatus(model.status),
            started_at=model.started_at,
            completed_at=model.completed_at,
            failure_reason=model.failure_reason,
            previous_release_id=model.previous_release_id,
            resulting_release_id=model.resulting_release_id,
            health_check_status=model.health_check_status,
            rollback_run_id=model.rollback_run_id,
            events=model.events,
        )

    async def save_backup(self, record: BackupRecordResponse) -> BackupRecordResponse:
        async with self._database.session() as session:
            model = await session.get(BackupRecordModel, record.id)
            if model is None:
                model = BackupRecordModel(id=record.id)
                session.add(model)
            model.environment_id = record.environment_id
            model.backup_type = record.backup_type
            model.storage_reference = record.storage_reference
            model.checksum = record.checksum
            model.encrypted = record.encrypted
            model.status = record.status.value
            model.started_at = record.started_at
            model.completed_at = record.completed_at
            model.verified_at = record.verified_at
            model.expires_at = record.expires_at
            model.failure_reason = record.failure_reason
            model.kms_key_reference = record.kms_key_reference
            model.source_release_id = record.source_release_id
            model.migration_revision = record.migration_revision
            model.retention_days = record.retention_days
            await session.commit()
        return record

    async def list_backups(self) -> tuple[BackupRecordResponse, ...]:
        async with self._database.session() as session:
            models = (await session.scalars(select(BackupRecordModel))).all()
        return tuple(
            BackupRecordResponse(
                id=model.id,
                environment_id=model.environment_id,
                backup_type=model.backup_type,
                storage_reference=model.storage_reference,
                checksum=model.checksum,
                encrypted=model.encrypted,
                status=BackupStatus(model.status),
                started_at=model.started_at,
                completed_at=model.completed_at,
                verified_at=model.verified_at,
                expires_at=model.expires_at,
                failure_reason=model.failure_reason,
                kms_key_reference=model.kms_key_reference,
                source_release_id=model.source_release_id,
                migration_revision=model.migration_revision,
                retention_days=model.retention_days,
            )
            for model in models
        )
