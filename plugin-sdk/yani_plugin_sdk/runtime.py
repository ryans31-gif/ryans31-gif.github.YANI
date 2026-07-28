"""Mock runtime used by SDK tests; it never executes plugin code."""

from typing import Any


class MockRuntime:
    def __init__(self) -> None:
        self.active = False

    def activate(self, declarations: dict[str, Any]) -> dict[str, Any]:
        self.active = True
        return {"healthy": True, "declaration_count": len(declarations)}

    def shutdown(self) -> None:
        self.active = False

