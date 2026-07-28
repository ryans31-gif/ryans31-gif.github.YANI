"""Allow only named, non-secret environment variables."""

import os
import re
from collections.abc import Mapping
from typing import ClassVar

from yani_backend.application.execution.exceptions import ExecutionValidationError

_SECRET_NAME = re.compile(
    r"(?i)(?:secret|token|password|passwd|api[_-]?key|private|credential|cookie)"
)


class EnvironmentFilter:
    _base_allowlist: ClassVar[set[str]] = {
        "PATH",
        "LANG",
        "LANGUAGE",
        "LC_ALL",
        "LC_CTYPE",
        "TZ",
        "CI",
        "PYTHONPATH",
        "PYTHONDONTWRITEBYTECODE",
        "PYTHONUNBUFFERED",
        "NODE_ENV",
        "NO_COLOR",
        "FORCE_COLOR",
        "YANI_RUN_DATABASE_TESTS",
    }

    def __init__(self, additional_allowlist: tuple[str, ...] = ()) -> None:
        self._allowlist = self._base_allowlist | set(additional_allowlist)

    def validate_names(self, names: tuple[str, ...]) -> tuple[str, ...]:
        normalized: list[str] = []
        for name in names:
            candidate = name.strip()
            if not candidate or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", candidate):
                raise ExecutionValidationError("Environment variable names must be explicit names")
            if _SECRET_NAME.search(candidate):
                raise ExecutionValidationError(
                    f"Secret-like environment variable '{candidate}' requires a secret reference"
                )
            if candidate not in self._allowlist:
                raise ExecutionValidationError(
                    f"Environment variable '{candidate}' is not allowlisted"
                )
            if candidate not in normalized:
                normalized.append(candidate)
        return tuple(normalized)

    def filtered(
        self, names: tuple[str, ...], source: Mapping[str, str] | None = None
    ) -> dict[str, str]:
        approved = self.validate_names(names)
        values = source if source is not None else os.environ
        return {name: values[name] for name in approved if name in values}
