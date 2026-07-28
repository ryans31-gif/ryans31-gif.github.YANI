"""Narrow runtime contract; no database or unrestricted service access."""

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class RuntimeResult:
    healthy: bool
    output: dict[str, Any] = field(default_factory=dict)
    safe_error: str | None = None
    latency_ms: int | None = None


class PluginRuntime(Protocol):
    async def activate(self, entrypoint: str, *, declarations: dict[str, Any]) -> RuntimeResult: ...

    async def health_check(self) -> RuntimeResult: ...

    async def shutdown(self) -> None: ...
