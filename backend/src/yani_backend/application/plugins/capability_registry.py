"""Deterministic capability registration with collision protection."""

from dataclasses import dataclass
from uuid import UUID

from yani_backend.application.plugins.exceptions import PluginConflictError


@dataclass(frozen=True, slots=True)
class CapabilityRegistration:
    name: str
    version: str
    plugin_id: UUID
    input_schema: dict[str, object]
    output_schema: dict[str, object]
    required_permissions: tuple[str, ...]
    priority: int = 0
    status: str = "healthy"


class CapabilityRegistry:
    def __init__(self) -> None:
        self._capabilities: dict[str, CapabilityRegistration] = {}

    def register(self, registration: CapabilityRegistration) -> CapabilityRegistration:
        current = self._capabilities.get(registration.name)
        if current is not None and current.plugin_id != registration.plugin_id:
            if registration.priority <= current.priority:
                raise PluginConflictError(f"capability collision: {registration.name}")
        self._capabilities[registration.name] = registration
        return registration

    def disable_plugin(self, plugin_id: UUID) -> None:
        self._capabilities = {
            name: item for name, item in self._capabilities.items() if item.plugin_id != plugin_id
        }

    def list(self) -> tuple[CapabilityRegistration, ...]:
        return tuple(self._capabilities.values())
