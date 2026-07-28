"""Safe uninstall facade; the manager owns authorization and data options."""

from uuid import UUID

from yani_backend.application.plugins.manager import PluginManager


class PluginUninstaller:
    def __init__(self, manager: PluginManager) -> None:
        self.manager = manager

    async def uninstall(self, plugin_id: str, user_id: UUID, *, delete_data: bool = False) -> None:
        await self.manager.uninstall(plugin_id, user_id, delete_data=delete_data)
