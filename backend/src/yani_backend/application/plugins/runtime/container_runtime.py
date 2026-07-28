"""Container-isolated plugin runtime through a dedicated runner worker."""

import asyncio
import base64
import json
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from yani_backend.application.plugins.runtime.base import RuntimeResult


@dataclass(frozen=True, slots=True)
class ContainerRuntimeConfig:
    image: str = "yani-plugin-runner:latest"
    package_root: Path | None = None
    network_enabled: bool = False
    run_as_user: str = "1000:1000"
    cpu_limit: float = 1.0
    memory_limit_mb: int = 512
    process_limit: int = 128
    timeout_seconds: float = 30.0
    output_limit: int = 100_000


class ContainerRuntime:
    """Backend-side client; only the worker process talks to Docker."""

    def __init__(self, config: ContainerRuntimeConfig) -> None:
        self.config = config
        self._worker: asyncio.subprocess.Process | None = None
        self._last_result = RuntimeResult(False, safe_error="inactive")

    def docker_arguments(self, entrypoint: str) -> list[str]:
        if self.config.package_root is None:
            raise ValueError("container runtime package root is not configured")
        package_root = self.config.package_root.resolve()
        candidate = (package_root / entrypoint).resolve()
        if candidate == package_root or package_root not in candidate.parents:
            raise ValueError("plugin entrypoint escapes package root")
        args = [
            "docker",
            "run",
            "--rm",
            "--init",
            "--read-only",
            "--network=none" if not self.config.network_enabled else "--network=bridge",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges:true",
            f"--user={self.config.run_as_user}",
            f"--cpus={self.config.cpu_limit}",
            f"--memory={self.config.memory_limit_mb}m",
            f"--pids-limit={self.config.process_limit}",
            "--mount",
            f"type=bind,src={package_root},dst=/plugin,readonly",
            "--mount",
            "type=tmpfs,dst=/tmp,tmpfs-size=67108864",
            self.config.image,
            f"/plugin/{candidate.relative_to(package_root).as_posix()}",
        ]
        return args

    async def activate(self, entrypoint: str, *, declarations: dict[str, Any]) -> RuntimeResult:
        del declarations
        if shutil.which("docker") is None:
            self._last_result = RuntimeResult(False, safe_error="docker runner is unavailable")
            return self._last_result
        try:
            args = self.docker_arguments(entrypoint)
        except ValueError as exc:
            self._last_result = RuntimeResult(False, safe_error=str(exc))
            return self._last_result
        spec = base64.b64encode(json.dumps({"args": args}).encode("utf-8"))
        self._worker = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "yani_backend.application.plugins.runtime.runner_worker",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(
                self._worker.communicate(spec), timeout=self.config.timeout_seconds
            )
        except TimeoutError:
            await self.shutdown()
            self._last_result = RuntimeResult(False, safe_error="container plugin timed out")
            return self._last_result
        output = (stdout + stderr)[: self.config.output_limit].decode("utf-8", errors="replace")
        self._last_result = RuntimeResult(
            self._worker.returncode == 0,
            {"output": output, "network_enabled": self.config.network_enabled},
            None if self._worker.returncode == 0 else "container plugin failed",
        )
        self._worker = None
        return self._last_result

    async def health_check(self) -> RuntimeResult:
        return self._last_result

    async def shutdown(self) -> None:
        if self._worker is not None and self._worker.returncode is None:
            self._worker.kill()
            await self._worker.wait()
        self._worker = None
