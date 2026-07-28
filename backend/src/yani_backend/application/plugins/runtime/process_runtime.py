"""Restricted subprocess runtime; executable plugins are never in FastAPI."""

import asyncio
import os
import time
from pathlib import Path

from yani_backend.application.plugins.runtime.base import RuntimeResult


class ProcessRuntime:
    def __init__(
        self, *, root: Path, timeout_seconds: float = 10, output_limit: int = 100_000
    ) -> None:
        self._root = root.resolve()
        self._timeout = timeout_seconds
        self._output_limit = output_limit
        self._process: asyncio.subprocess.Process | None = None

    async def activate(self, entrypoint: str, *, declarations: dict[str, object]) -> RuntimeResult:
        del declarations
        candidate = (self._root / entrypoint).resolve()
        if self._root not in candidate.parents or candidate == self._root:
            return RuntimeResult(False, safe_error="plugin entrypoint escapes package root")
        started = time.monotonic()
        env = {"PATH": os.environ.get("PATH", ""), "LANG": "C.UTF-8"}
        try:
            self._process = await asyncio.create_subprocess_exec(
                str(candidate),
                cwd=str(self._root),
                env=env,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(self._process.communicate(), self._timeout)
        except (OSError, TimeoutError) as exc:
            await self.shutdown()
            return RuntimeResult(False, safe_error=type(exc).__name__)
        output = (stdout + stderr)[: self._output_limit].decode("utf-8", errors="replace")
        return RuntimeResult(
            self._process.returncode == 0,
            {"output": output},
            None,
            int((time.monotonic() - started) * 1000),
        )

    async def health_check(self) -> RuntimeResult:
        return RuntimeResult(self._process is None or self._process.returncode == 0)

    async def shutdown(self) -> None:
        if self._process and self._process.returncode is None:
            self._process.kill()
            await self._process.wait()
        self._process = None
