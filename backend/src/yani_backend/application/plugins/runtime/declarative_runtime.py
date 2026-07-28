"""Runtime for validated declarations; it never imports plugin code."""

from typing import Any

from yani_backend.application.plugins.runtime.base import RuntimeResult


class DeclarativeRuntime:
    def __init__(self) -> None:
        self._active = False
        self._declarations: dict[str, Any] = {}

    async def activate(self, entrypoint: str, *, declarations: dict[str, Any]) -> RuntimeResult:
        if entrypoint not in {"plugin.json", "manifest.json", "declarative"}:
            return RuntimeResult(
                False, safe_error="declarative plugins may not execute an entrypoint"
            )
        if any(str(key).startswith(("__", "import", "exec")) for key in declarations):
            return RuntimeResult(False, safe_error="unsafe declarative key")
        self._declarations = dict(declarations)
        self._active = True
        return RuntimeResult(True, {"declaration_count": len(self._declarations)})

    async def health_check(self) -> RuntimeResult:
        return RuntimeResult(self._active)

    async def shutdown(self) -> None:
        self._active = False
        self._declarations.clear()
