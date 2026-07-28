"""Execution runner protocol."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from uuid import UUID

from yani_backend.application.execution.cancellation import CancellationToken
from yani_backend.application.execution.schemas import (
    ExecutionCommandSpec,
    ExecutionStream,
    ResourceLimits,
    RunnerResult,
    RunnerType,
)

OutputCallback = Callable[[ExecutionStream, str], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class RunnerRequest:
    job_id: UUID
    command: ExecutionCommandSpec
    workspace_root: Path
    resource_limits: ResourceLimits
    environment: dict[str, str]
    modifications_approved: bool


@dataclass(frozen=True, slots=True)
class RunnerCapability:
    available: bool
    runner_type: RunnerType
    detail: str
    reduced_isolation: bool


class ExecutionRunner(Protocol):
    runner_type: RunnerType

    async def capability(self) -> RunnerCapability: ...
    async def run(
        self,
        request: RunnerRequest,
        cancellation: CancellationToken,
        output: OutputCallback,
    ) -> RunnerResult: ...
