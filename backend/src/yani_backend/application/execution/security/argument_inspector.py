"""Reject hidden, chained, destructive, and workspace-escaping arguments."""

import re

from yani_backend.application.execution.exceptions import ExecutionValidationError
from yani_backend.application.execution.schemas import CommandCategory

_CHAINING = re.compile(r"(?:&&|\|\||[;|<>`\r\n])")
_VARIABLE_EXPANSION = re.compile(r"(?:\$\{|\$[A-Za-z_]|%[A-Za-z_][A-Za-z0-9_]*%)")
_ENCODED = re.compile(r"(?i)(?:-enc(?:odedcommand)?|--encoded-command|frombase64|base64\s+-d)")
_SYSTEM_PATH = re.compile(
    r"(?i)(?:^|[/\\])(?:windows|system32|etc|proc|sys|dev|users[/\\][^/\\]+[/\\](?:appdata|\.ssh)|\.git[/\\]config)(?:$|[/\\])"
)
_DETACHED = {"--detach", "-d", "--background", "--daemon", "start-process", "nohup"}
_GIT_READ_ONLY = {
    "status",
    "diff",
    "log",
    "show",
    "branch",
    "rev-parse",
    "ls-files",
    "grep",
    "describe",
}


class ArgumentInspector:
    def validate(self, executable: str, arguments: tuple[str, ...]) -> None:
        if len(arguments) > 128:
            raise ExecutionValidationError("Command has too many arguments")
        for argument in arguments:
            if len(argument) > 4096:
                raise ExecutionValidationError("Command argument is too large")
            if _CHAINING.search(argument):
                raise ExecutionValidationError("Shell chaining and redirection are not allowed")
            if _VARIABLE_EXPANSION.search(argument):
                raise ExecutionValidationError("Environment-variable expansion is not allowed")
            if _ENCODED.search(argument):
                raise ExecutionValidationError("Encoded command execution is not allowed")
            if _SYSTEM_PATH.search(argument.replace(":", "")):
                raise ExecutionValidationError("System and credential-store paths are not allowed")
            if argument.lower() in _DETACHED:
                raise ExecutionValidationError("Detached or persistent processes are not allowed")
            if ".." in argument.replace("\\", "/").split("/"):
                raise ExecutionValidationError("Parent-directory traversal is not allowed")
        self._validate_tool_specific(executable, arguments)

    def _validate_tool_specific(self, executable: str, arguments: tuple[str, ...]) -> None:
        lowered = tuple(argument.lower() for argument in arguments)
        if executable in {"python", "python3", "node"} and any(
            argument in {"-c", "--eval", "-e"} for argument in lowered
        ):
            raise ExecutionValidationError("Inline code execution is not allowed")
        if executable == "git":
            command = next((argument for argument in lowered if not argument.startswith("-")), "")
            if command not in _GIT_READ_ONLY:
                raise ExecutionValidationError("Git is limited to read-only inspection commands")
        if executable == "docker" and any(
            argument in {"--privileged", "--network=host", "--pid=host", "--device", "-v"}
            or "docker.sock" in argument
            for argument in lowered
        ):
            raise ExecutionValidationError("Unsafe Docker arguments are not allowed")
        if any(argument in {"--global", "-g", "--system"} for argument in lowered):
            raise ExecutionValidationError("System-wide package installation is not allowed")

    def infer_category(
        self, executable: str, arguments: tuple[str, ...], default: CommandCategory
    ) -> CommandCategory:
        lowered = tuple(argument.lower() for argument in arguments)
        words = set(lowered)
        if executable in {"pytest", "vitest"} or words & {"test", "tests", "pytest", "vitest"}:
            return CommandCategory.TEST
        if executable in {"ruff", "eslint"} or words & {"lint", "eslint", "ruff"}:
            if "format" not in words and "--fix" not in words:
                return CommandCategory.LINT
        if executable == "prettier" or words & {"format", "--fix", "--write"}:
            return CommandCategory.FORMAT
        if executable in {"mypy", "tsc"} or words & {"typecheck", "type-check", "mypy", "tsc"}:
            return CommandCategory.TYPE_CHECK
        if words & {"build", "compile", "package"}:
            return CommandCategory.BUILD
        if executable == "alembic" or words & {"migrate", "migration", "upgrade", "downgrade"}:
            return CommandCategory.MIGRATION
        if executable in {"npm", "npx", "pnpm", "yarn"} and words & {
            "install",
            "ci",
            "add",
            "update",
        }:
            return CommandCategory.DEPENDENCY_INSTALL
        if executable == "python" and words & {"-m", "pip"} and words & {"install", "download"}:
            return CommandCategory.DEPENDENCY_INSTALL
        if words & {"dev", "serve", "server", "start"}:
            return CommandCategory.DEVELOPMENT_SERVICE
        if words & {"--version", "-v", "version"}:
            return CommandCategory.VERSION_CHECK
        return default
