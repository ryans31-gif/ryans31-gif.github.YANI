"""Update facade preserving explicit approval and permission review."""

from uuid import UUID

from yani_backend.application.plugins.manager import PluginManager
from yani_backend.application.plugins.schemas import PluginInstallRequest, PluginInstallResponse


class PluginUpdater:
    def __init__(self, manager: PluginManager) -> None:
        self.manager = manager

    async def update(
        self, plugin_id: str, user_id: UUID, request: PluginInstallRequest
    ) -> PluginInstallResponse:
        return await self.manager.update(plugin_id, user_id, request)
