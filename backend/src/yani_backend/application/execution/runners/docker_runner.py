"""Docker sandbox runner with fixed isolation controls."""

import asyncio
import os
from pathlib import Path
from uuid import uuid4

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
from yani_backend.application.execution.schemas import RunnerResult, RunnerType
from yani_backend.application.execution.security import SecretFilter


class DockerRunner:
    runner_type = RunnerType.DOCKER

    def __init__(
        self,
        *,
        image: str,
        approved_images: tuple[str, ...],
        docker_executable: str = "docker",
    ) -> None:
        if image not in approved_images:
            raise ExecutionDeniedError("Configured Docker image is not approved")
        self._image = image
        self._approved_images = approved_images
        self._docker = docker_executable
        self._secret_filter = SecretFilter()

    async def capability(self) -> RunnerCapability:
        try:
            process = await asyncio.create_subprocess_exec(
                self._docker,
                "version",
                "--format",
                "{{.Server.Version}}",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await asyncio.wait_for(process.communicate(), timeout=5)
        except (OSError, TimeoutError):
            return RunnerCapability(False, self.runner_type, "Docker is unavailable", False)
        if process.returncode != 0:
            return RunnerCapability(False, self.runner_type, "Docker daemon is unavailable", False)
        version = stdout.decode(errors="replace").strip() or "unknown"
        return RunnerCapability(
            True,
            self.runner_type,
            f"Docker {version}; non-root, no-new-privileges, network disabled by default",
            False,
        )

    async def run(
        self,
        request: RunnerRequest,
        cancellation: CancellationToken,
        output: OutputCallback,
    ) -> RunnerResult:
        capability = await self.capability()
        if not capability.available:
            raise RunnerUnavailableError(capability.detail)
        if request.command.network.required and request.command.approval_status.value != "approved":
            raise ExecutionDeniedError("Network access requires explicit command approval")
        if request.command.expected_changes and not request.modifications_approved:
            raise ExecutionDeniedError("Writable Docker mounts require explicit approval")
        container_name = f"yani-exec-{uuid4().hex[:16]}"
        environment = {
            "LANG": os.environ.get("LANG", "C.UTF-8"),
        }
        environment.update(
            {
                name: value
                for name, value in request.environment.items()
                if name.upper() != "PATH"
            }
        )
        arguments = self.build_arguments(
            request, container_name=container_name, environment=environment
        )
        try:
            return await run_process(
                arguments=arguments,
                cwd=Path.cwd(),
                environment=environment,
                timeout_seconds=request.command.timeout_seconds,
                output_limit=request.resource_limits.output_bytes,
                cancellation=cancellation,
                output=output,
                secret_filter=self._secret_filter,
            )
        finally:
            cleanup = await asyncio.create_subprocess_exec(
                self._docker,
                "rm",
                "--force",
                container_name,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            try:
                await asyncio.wait_for(cleanup.wait(), timeout=5)
            except TimeoutError:
                cleanup.kill()

    def build_arguments(
        self,
        request: RunnerRequest,
        *,
        container_name: str,
        environment: dict[str, str],
    ) -> tuple[str, ...]:
        """Build an inspectable Docker argv without invoking a shell."""
        workspace = request.workspace_root.resolve()
        mount = f"type=bind,src={workspace},dst=/workspace"
        if not request.command.expected_changes:
            mount += ",readonly"
        workdir = "/workspace"
        if request.command.working_directory != ".":
            workdir += f"/{request.command.working_directory}"
        network = "bridge" if request.command.network.required else "none"
        environment_arguments = tuple(
            item
            for name, value in environment.items()
            for item in ("--env", f"{name}={value}")
        )
        return (
            self._docker,
            "run",
            "--rm",
            "--name",
            container_name,
            "--network",
            network,
            "--cpus",
            str(request.resource_limits.cpu_count),
            "--memory",
            f"{request.resource_limits.memory_mb}m",
            "--pids-limit",
            str(request.resource_limits.process_count),
            "--user",
            "65532:65532",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges:true",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=64m",
            "--mount",
            mount,
            "--workdir",
            workdir,
            *environment_arguments,
            self._image,
            request.command.executable,
            *request.command.arguments,
        )
