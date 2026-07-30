"""Container-isolated plugin runtime through a dedicated runner worker."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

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
    runner_url: str | None = None
    runner_token: str | None = None


class ContainerRuntime:
    """Backend-side client; only the worker process talks to Docker."""

    def __init__(self, config: ContainerRuntimeConfig) -> None:
        self.config = config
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
        if self.config.runner_url is None or self.config.runner_token is None:
            self._last_result = RuntimeResult(
                False, safe_error="dedicated plugin runner is not configured"
            )
            return self._last_result
        try:
            if self.config.package_root is None:
                raise ValueError("container runtime package root is not configured")
            package_root = self.config.package_root.resolve()
            candidate = (package_root / entrypoint).resolve()
            if candidate == package_root or package_root not in candidate.parents:
                raise ValueError("plugin entrypoint escapes package root")
        except ValueError as exc:
            self._last_result = RuntimeResult(False, safe_error=str(exc))
            return self._last_result
        try:
            async with httpx.AsyncClient(
                trust_env=False, timeout=self.config.timeout_seconds + 5
            ) as client:
                response = await client.post(
                    f"{self.config.runner_url.rstrip('/')}/run",
                    headers={"X-Runner-Token": self.config.runner_token},
                    json={
                        "image": self.config.image,
                        "entrypoint": "sh",
                        "package_relative_path": entrypoint,
                        "timeout_seconds": self.config.timeout_seconds,
                    },
                )
                response.raise_for_status()
                payload = response.json()
            output = str(payload.get("stdout", ""))[: self.config.output_limit]
            exit_code = payload.get("exit_code")
            self._last_result = RuntimeResult(
                exit_code == 0,
                {"output": output, "network_enabled": False, "exit_code": exit_code},
                None if exit_code == 0 else "container plugin failed",
            )
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            self._last_result = RuntimeResult(
                False, safe_error=f"plugin runner failed: {type(exc).__name__}"
            )
        return self._last_result

    async def health_check(self) -> RuntimeResult:
        return self._last_result

    async def shutdown(self) -> None:
        return None
