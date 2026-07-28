"""Executable allowlist and category mapping."""

from pathlib import PurePath
from typing import ClassVar

from yani_backend.application.execution.exceptions import ExecutionValidationError
from yani_backend.application.execution.schemas import CommandCategory


class ExecutablePolicy:
    _categories: ClassVar[dict[str, CommandCategory]] = {
        "python": CommandCategory.PROJECT_SCRIPT,
        "python3": CommandCategory.PROJECT_SCRIPT,
        "pytest": CommandCategory.TEST,
        "ruff": CommandCategory.LINT,
        "mypy": CommandCategory.TYPE_CHECK,
        "alembic": CommandCategory.MIGRATION,
        "node": CommandCategory.PROJECT_SCRIPT,
        "npm": CommandCategory.PROJECT_SCRIPT,
        "npx": CommandCategory.PROJECT_SCRIPT,
        "pnpm": CommandCategory.PROJECT_SCRIPT,
        "yarn": CommandCategory.PROJECT_SCRIPT,
        "tsc": CommandCategory.TYPE_CHECK,
        "eslint": CommandCategory.LINT,
        "prettier": CommandCategory.FORMAT,
        "vitest": CommandCategory.TEST,
        "docker": CommandCategory.PROJECT_SCRIPT,
        "git": CommandCategory.READ_ONLY_INSPECTION,
        "make": CommandCategory.PROJECT_SCRIPT,
        "just": CommandCategory.PROJECT_SCRIPT,
        "task": CommandCategory.PROJECT_SCRIPT,
    }
    _forbidden: ClassVar[set[str]] = {
        "bash",
        "sh",
        "zsh",
        "fish",
        "cmd",
        "cmd.exe",
        "powershell",
        "powershell.exe",
        "pwsh",
        "sudo",
        "su",
        "doas",
        "runas",
        "reg",
        "regedit",
        "diskpart",
        "format",
        "mkfs",
        "mount",
        "curl",
        "wget",
        "ssh",
    }

    def validate(self, executable: str) -> tuple[str, CommandCategory]:
        normalized = executable.strip().lower()
        if not normalized:
            raise ExecutionValidationError("Executable is required")
        if PurePath(normalized).name != normalized or "/" in normalized or "\\" in normalized:
            raise ExecutionValidationError(
                "Executable paths are not accepted; use an approved tool name"
            )
        if normalized in self._forbidden:
            raise ExecutionValidationError(f"Executable '{normalized}' is forbidden")
        category = self._categories.get(normalized)
        if category is None:
            raise ExecutionValidationError(f"Executable '{normalized}' is not authorized")
        return normalized, category
