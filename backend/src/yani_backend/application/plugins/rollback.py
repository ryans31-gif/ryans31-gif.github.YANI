"""Rollback facade that never restores revoked permissions."""

from uuid import UUID

from yani_backend.application.plugins.manager import PluginManager
from yani_backend.application.plugins.schemas import InstalledPluginResponse


class PluginRollback:
    def __init__(self, manager: PluginManager) -> None:
        self.manager = manager

    async def rollback(self, plugin_id: str, user_id: UUID) -> InstalledPluginResponse:
        return await self.manager.rollback(plugin_id, user_id)
