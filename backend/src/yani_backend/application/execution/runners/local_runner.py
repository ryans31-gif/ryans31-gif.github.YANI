"""Explicitly enabled reduced-isolation local runner."""

import os

from yani_backend.application.execution.cancellation import CancellationToken
from yani_backend.application.execution.exceptions import (
    ExecutionDeniedError,
    RunnerUnavailableError,
)
from yani_backend.application.execution.runners.base import (
    OutputCallback,
    RunnerCapability,
    RunnerRequest,
)
from yani_backend.application.execution.runners.process import run_process
from yani_backend.application.execution.schemas import (
    ExecutionStream,
    RiskLevel,
    RunnerResult,
    RunnerType,
)
from yani_backend.application.execution.security import EnvironmentFilter, PathGuard, SecretFilter


class LocalRunner:
    runner_type = RunnerType.LOCAL

    def __init__(
        self, *, enabled: bool, environment_filter: EnvironmentFilter | None = None
    ) -> None:
        self._enabled = enabled
        self._environment_filter = environment_filter or EnvironmentFilter()
        self._secret_filter = SecretFilter()

    async def capability(self) -> RunnerCapability:
        return RunnerCapability(
            self._enabled,
            self.runner_type,
            "Reduced isolation: direct host process spawning inside the configured workspace",
            True,
        )

    async def run(
        self,
        request: RunnerRequest,
        cancellation: CancellationToken,
        output: OutputCallback,
    ) -> RunnerResult:
        if not self._enabled:
            raise RunnerUnavailableError("Local execution is disabled")
        if request.command.risk_level is RiskLevel.CRITICAL:
            raise ExecutionDeniedError("Critical commands cannot use the local runner")
        if request.command.expected_changes and not request.modifications_approved:
            raise ExecutionDeniedError("Local file modifications require explicit approval")
        path_guard = PathGuard(request.workspace_root)
        cwd = path_guard.resolve(request.command.working_directory)
        environment_names = tuple(
            dict.fromkeys(("PATH", "LANG", "LC_ALL", *request.command.environment_variable_names))
        )
        environment = self._environment_filter.filtered(environment_names, os.environ)
        await output(
            ExecutionStream.SYSTEM,
            "Warning: local execution has reduced isolation compared with Docker.\n",
        )
        return await run_process(
            arguments=(request.command.executable, *request.command.arguments),
            cwd=cwd,
            environment=environment,
            timeout_seconds=request.command.timeout_seconds,
            output_limit=request.resource_limits.output_bytes,
            cancellation=cancellation,
            output=output,
            secret_filter=self._secret_filter,
        )
