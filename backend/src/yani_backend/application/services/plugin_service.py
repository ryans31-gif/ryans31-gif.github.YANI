"""Service facade for the authenticated plugin manager."""

from uuid import UUID

from yani_backend.application.plugins.manager import PluginManager
from yani_backend.application.plugins.schemas import (
    InstalledPluginResponse,
    PluginInstallRequest,
    PluginInstallResponse,
)


class PluginService:
    def __init__(self, manager: PluginManager) -> None:
        self._manager = manager

    async def list(self, user_id: UUID) -> tuple[InstalledPluginResponse, ...]:
        return await self._manager.list(user_id)

    async def install(self, user_id: UUID, request: PluginInstallRequest) -> PluginInstallResponse:
        return await self._manager.install(user_id, request)
