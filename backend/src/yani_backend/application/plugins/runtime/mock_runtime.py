"""Deterministic runtime for tests and local development."""

from yani_backend.application.plugins.runtime.base import RuntimeResult


class MockRuntime:
    def __init__(self, *, healthy: bool = True) -> None:
        self.healthy = healthy
        self.active = False

    async def activate(self, entrypoint: str, *, declarations: dict[str, object]) -> RuntimeResult:
        self.active = self.healthy
        return RuntimeResult(self.healthy, {"entrypoint": entrypoint, "declarations": declarations})

    async def health_check(self) -> RuntimeResult:
        return RuntimeResult(self.active and self.healthy)

    async def shutdown(self) -> None:
        self.active = False
