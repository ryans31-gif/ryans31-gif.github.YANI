"""Direct subprocess helper with bounded streaming and cancellation."""

import asyncio
import os
import signal
import subprocess
from collections.abc import Awaitable, Callable
from pathlib import Path
from time import monotonic

from yani_backend.application.execution.cancellation import CancellationToken
from yani_backend.application.execution.schemas import (
    ExecutionStatus,
    ExecutionStream,
    RunnerResult,
)
from yani_backend.application.execution.security.secret_filter import SecretFilter


async def run_process(
    *,
    arguments: tuple[str, ...],
    cwd: Path,
    environment: dict[str, str],
    timeout_seconds: int,
    output_limit: int,
    cancellation: CancellationToken,
    output: Callable[[ExecutionStream, str], Awaitable[None]],
    secret_filter: SecretFilter,
) -> RunnerResult:
    started = monotonic()
    creationflags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    process = await asyncio.create_subprocess_exec(
        *arguments,
        cwd=cwd,
        env=environment,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        creationflags=creationflags,
        start_new_session=os.name != "nt",
    )
    used = 0
    truncated = False

    async def drain(reader: asyncio.StreamReader | None, stream: ExecutionStream) -> None:
        nonlocal used, truncated
        if reader is None:
            return
        while chunk := await reader.read(4096):
            if used >= output_limit:
                truncated = True
                continue
            remaining = output_limit - used
            decoded = secret_filter.redact(chunk[:remaining].decode("utf-8", errors="replace"))
            used += min(len(chunk), remaining)
            await output(stream, decoded)
            if len(chunk) > remaining:
                truncated = True

    stdout_task = asyncio.create_task(drain(process.stdout, ExecutionStream.STDOUT))
    stderr_task = asyncio.create_task(drain(process.stderr, ExecutionStream.STDERR))
    wait_task = asyncio.create_task(process.wait())
    cancel_task = asyncio.create_task(cancellation.wait())
    status = ExecutionStatus.FAILED
    failure_reason: str | None = None
    exit_code: int | None = None
    try:
        done, _ = await asyncio.wait(
            {wait_task, cancel_task},
            timeout=timeout_seconds,
            return_when=asyncio.FIRST_COMPLETED,
        )
        if wait_task in done:
            exit_code = wait_task.result()
            status = ExecutionStatus.COMPLETED if exit_code == 0 else ExecutionStatus.FAILED
        elif cancel_task in done:
            status = ExecutionStatus.CANCELLED
            failure_reason = "Execution was cancelled"
            _terminate_process_group(process)
        else:
            status = ExecutionStatus.TIMED_OUT
            failure_reason = f"Execution exceeded {timeout_seconds} seconds"
            _terminate_process_group(process)
        if process.returncode is None:
            try:
                await asyncio.wait_for(process.wait(), timeout=2)
            except TimeoutError:
                _kill_process_group(process)
                await process.wait()
        exit_code = process.returncode if exit_code is None else exit_code
    finally:
        cancel_task.cancel()
        await asyncio.gather(stdout_task, stderr_task, return_exceptions=True)
    return RunnerResult(
        exit_code=exit_code,
        status=status,
        duration_ms=int((monotonic() - started) * 1000),
        output_truncated=truncated,
        failure_reason=failure_reason,
    )


def _terminate_process_group(process: asyncio.subprocess.Process) -> None:
    """Best-effort graceful termination for the isolated process group."""
    if process.returncode is not None:
        return
    if os.name == "nt":
        process.send_signal(signal.CTRL_BREAK_EVENT)
    else:
        os.kill(-process.pid, signal.SIGTERM)


def _kill_process_group(process: asyncio.subprocess.Process) -> None:
    """Force termination of the process group after the grace period."""
    if process.returncode is not None:
        return
    if os.name == "nt":
        process.kill()
    else:
        os.kill(-process.pid, 9)
