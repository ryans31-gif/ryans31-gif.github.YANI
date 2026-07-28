"""Quarantine policy facade."""

from uuid import UUID

from yani_backend.application.plugins.health_monitor import PluginHealthMonitor
from yani_backend.application.plugins.manager import PluginManager


class PluginQuarantine:
    def __init__(self, manager: PluginManager, monitor: PluginHealthMonitor | None = None) -> None:
        self.manager = manager
        self.monitor = monitor or PluginHealthMonitor()

    async def apply(self, plugin_id: str, user_id: UUID, reason: str) -> None:
        await self.manager.quarantine(plugin_id, user_id, reason)
