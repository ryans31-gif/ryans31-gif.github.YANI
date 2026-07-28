"""Deterministic runner for tests and offline development."""

import asyncio
from time import monotonic

from yani_backend.application.execution.cancellation import CancellationToken
from yani_backend.application.execution.runners.base import (
    OutputCallback,
    RunnerCapability,
    RunnerRequest,
)
from yani_backend.application.execution.schemas import (
    ExecutionStatus,
    ExecutionStream,
    RunnerResult,
    RunnerType,
)
from yani_backend.application.execution.security.secret_filter import SecretFilter


class MockRunner:
    runner_type = RunnerType.MOCK

    def __init__(
        self,
        *,
        chunks: tuple[tuple[ExecutionStream, str], ...] = (
            (ExecutionStream.STDOUT, "Mock execution completed.\n"),
        ),
        exit_code: int = 0,
        delay_seconds: float = 0,
    ) -> None:
        self._chunks = chunks
        self._exit_code = exit_code
        self._delay_seconds = delay_seconds
        self._secret_filter = SecretFilter()

    async def capability(self) -> RunnerCapability:
        return RunnerCapability(True, self.runner_type, "Deterministic mock runner", False)

    async def run(
        self,
        request: RunnerRequest,
        cancellation: CancellationToken,
        output: OutputCallback,
    ) -> RunnerResult:
        started = monotonic()
        used = 0
        truncated = False
        for stream, chunk in self._chunks:
            if cancellation.cancelled:
                return RunnerResult(
                    None,
                    ExecutionStatus.CANCELLED,
                    int((monotonic() - started) * 1000),
                    truncated,
                    "Execution was cancelled",
                )
            if self._delay_seconds:
                try:
                    await asyncio.wait_for(cancellation.wait(), timeout=self._delay_seconds)
                    return RunnerResult(
                        None,
                        ExecutionStatus.CANCELLED,
                        int((monotonic() - started) * 1000),
                        truncated,
                        "Execution was cancelled",
                    )
                except TimeoutError:
                    pass
            remaining = request.resource_limits.output_bytes - used
            if remaining <= 0:
                truncated = True
                continue
            encoded = chunk.encode()
            content = self._secret_filter.redact(encoded[:remaining].decode(errors="replace"))
            used += min(len(encoded), remaining)
            truncated = truncated or len(encoded) > remaining
            await output(stream, content)
        status = ExecutionStatus.COMPLETED if self._exit_code == 0 else ExecutionStatus.FAILED
        return RunnerResult(
            self._exit_code,
            status,
            int((monotonic() - started) * 1000),
            truncated,
            None if self._exit_code == 0 else "Mock command failed",
        )
