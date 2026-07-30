"""Persistent operations adapter used by deployment services.

The deterministic manager remains useful for unit tests; production callers can
use this repository to persist release, plan, run, and backup records.
"""

from datetime import UTC, datetime

from sqlalchemy import select

from yani_backend.application.operations.schemas import DeploymentPlan, Release
from yani_backend.infrastructure.database import Database
from yani_backend.infrastructure.database.models import DeploymentPlan as DeploymentPlanModel
from yani_backend.infrastructure.database.models import Release as ReleaseModel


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

    async def list_releases(self) -> tuple[Release, ...]:
        async with self._database.session() as session:
            models = (
                await session.scalars(select(ReleaseModel).order_by(ReleaseModel.created_at.desc()))
            ).all()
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

    async def save_plan(self, plan: DeploymentPlan) -> DeploymentPlan:
        model = DeploymentPlanModel(
            id=plan.id,
            environment_id=plan.environment_id,
            release_id=plan.release_id,
            purpose=plan.purpose,
            services_affected=plan.services_affected,
            configuration_changes=plan.configuration_changes,
            secret_references=plan.secret_references,
            migrations=plan.migrations,
            infrastructure_changes=plan.infrastructure_changes,
            expected_downtime_seconds=plan.expected_downtime_seconds,
            risk_level=plan.risk_level.value,
            strategy=plan.strategy,
            rollback_plan=plan.rollback_plan,
            backup_required=plan.backup_required,
            approval_status=plan.approval_status.value,
            scheduled_for=plan.scheduled_for,
            created_by_user_id=plan.created_by_user_id,
        )
        async with self._database.session() as session:
            session.add(model)
            await session.commit()
        return plan
