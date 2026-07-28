"""Temporary execution permission grants."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from yani_backend.application.execution.repository import ExecutionRepositoryPort
from yani_backend.application.execution.schemas import (
    CommandCategory,
    PermissionGrantRecord,
    PermissionScope,
)


class PermissionGrantService:
    def __init__(self, repository: ExecutionRepositoryPort) -> None:
        self._repository = repository

    async def create(
        self,
        *,
        user_id: UUID,
        project_id: UUID | None,
        capability: str,
        scope: PermissionScope,
        allowed_categories: tuple[CommandCategory, ...],
        allowed_directories: tuple[str, ...],
        network_allowed: bool,
        modifications_allowed: bool,
        expires_at: datetime | None,
        maximum_uses: int | None,
    ) -> PermissionGrantRecord:
        if scope is PermissionScope.GLOBAL_LOW_RISK:
            network_allowed = False
            modifications_allowed = False
        grant = PermissionGrantRecord(
            id=uuid4(),
            user_id=user_id,
            project_id=project_id,
            capability=capability,
            scope=scope,
            allowed_categories=allowed_categories,
            allowed_directories=allowed_directories,
            network_allowed=network_allowed,
            modifications_allowed=modifications_allowed,
            expires_at=expires_at,
            maximum_uses=maximum_uses,
            use_count=0,
            revoked_at=None,
            created_at=datetime.now(UTC),
        )
        return await self._repository.add_grant(grant)

    async def active(
        self, user_id: UUID, project_id: UUID | None
    ) -> tuple[PermissionGrantRecord, ...]:
        now = datetime.now(UTC)
        return tuple(
            grant
            for grant in await self._repository.list_grants(user_id, project_id)
            if grant.is_available(now=now)
        )

    async def consume(self, grant_id: UUID, user_id: UUID) -> bool:
        return await self._repository.consume_grant(grant_id, user_id)

    async def revoke(self, grant_id: UUID, user_id: UUID) -> bool:
        return await self._repository.revoke_grant(grant_id, user_id, datetime.now(UTC))
