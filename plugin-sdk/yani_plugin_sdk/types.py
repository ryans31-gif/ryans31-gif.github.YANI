"""Stable, dependency-free SDK contracts for plugin authors."""

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class Capability:
    name: str
    version: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    required_permissions: tuple[str, ...] = ()


class PermissionClient(Protocol):
    def allowed(self, permission: str) -> bool: ...


class EventClient(Protocol):
    def emit_safe_event(self, name: str, metadata: dict[str, Any]) -> None: ...

    def subscribe_event(self, name: str) -> None: ...


class HealthCheck(Protocol):
    def health_check(self) -> dict[str, Any]: ...

