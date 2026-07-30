"""Isolated restore-test result contract."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RestoreTestResult:
    success: bool
    checks: tuple[str, ...]
    safe_error: str | None = None
