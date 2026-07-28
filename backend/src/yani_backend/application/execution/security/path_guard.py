"""Workspace path validation without filesystem mutation."""

import re
from pathlib import Path, PurePosixPath

from yani_backend.application.execution.exceptions import ExecutionValidationError

_URI_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


class PathGuard:
    def __init__(self, workspace_root: Path) -> None:
        self.workspace_root = workspace_root.resolve()

    def validate_relative(self, value: str, *, allow_current: bool = True) -> str:
        normalized = value.strip().replace("\\", "/")
        if allow_current and normalized in {"", "."}:
            return "."
        if not normalized:
            raise ExecutionValidationError("Workspace-relative path is required")
        if _URI_SCHEME.match(normalized):
            raise ExecutionValidationError("URI schemes are not allowed in execution paths")
        candidate = PurePosixPath(normalized)
        if candidate.is_absolute() or re.match(r"^[a-zA-Z]:", normalized):
            raise ExecutionValidationError("Absolute paths are not allowed")
        if ".." in candidate.parts:
            raise ExecutionValidationError("Parent-directory traversal is not allowed")
        resolved = (self.workspace_root / Path(*candidate.parts)).resolve()
        try:
            resolved.relative_to(self.workspace_root)
        except ValueError as exc:
            raise ExecutionValidationError("Path escapes the authorized workspace") from exc
        return candidate.as_posix()

    def resolve(self, value: str) -> Path:
        normalized = self.validate_relative(value)
        return self.workspace_root if normalized == "." else self.workspace_root / normalized
