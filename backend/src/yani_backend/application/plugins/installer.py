"""Lifecycle facade used by jobs or alternate API adapters."""

from uuid import UUID

from yani_backend.application.plugins.manager import PluginManager
from yani_backend.application.plugins.schemas import PluginInstallRequest, PluginInstallResponse


class PluginInstaller:
    def __init__(self, manager: PluginManager) -> None:
        self.manager = manager

    async def preview(self, user_id: UUID, request: PluginInstallRequest) -> PluginInstallResponse:
        return await self.manager.preview(user_id, request)

    async def install(self, user_id: UUID, request: PluginInstallRequest) -> PluginInstallResponse:
        return await self.manager.install(user_id, request)
