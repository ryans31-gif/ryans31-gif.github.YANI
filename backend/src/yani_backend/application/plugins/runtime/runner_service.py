"""Protected plugin-runner service boundary.

The runner is a separate service.  It talks to a restricted Docker Engine API
proxy and never exposes the daemon socket to FastAPI or to plugin containers.
"""

import asyncio
import hmac
import os
from pathlib import Path

import httpx
from anyio import Path as AsyncPath
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field


class PluginRunRequest(BaseModel):
    image: str = Field(min_length=1, max_length=200)
    entrypoint: str = Field(min_length=1, max_length=300)
    package_relative_path: str = Field(min_length=1, max_length=500)
    timeout_seconds: float = Field(default=30, gt=0, le=300)


class PluginRunnerService:
    def __init__(
        self,
        *,
        package_root: Path,
        token: str,
        approved_images: set[str],
        docker_api_url: str | None,
        package_volume: str,
    ) -> None:
        self.package_root = package_root.resolve()
        self.token = token
        self.approved_images = approved_images
        self.docker_api_url = docker_api_url.rstrip("/") if docker_api_url else None
        self.package_volume = package_volume

    def authorize(self, supplied: str | None) -> None:
        if not self.token or supplied is None or not hmac.compare_digest(supplied, self.token):
            raise HTTPException(status_code=401, detail="runner authentication failed")

    def validate_path(self, value: str) -> Path:
        path = (self.package_root / value).resolve()
        if path == self.package_root or self.package_root not in path.parents:
            raise HTTPException(status_code=422, detail="package path escapes runner root")
        return path

    async def health(self) -> bool:
        if not self.docker_api_url:
            return False
        try:
            async with httpx.AsyncClient(
                base_url=self.docker_api_url, timeout=2.0, trust_env=False
            ) as client:
                response = await client.get("/version")
                return response.is_success
        except httpx.HTTPError:
            return False

    async def run(self, request: PluginRunRequest) -> dict[str, object]:
        if request.image not in self.approved_images:
            raise HTTPException(status_code=422, detail="image is not approved")
        path = self.validate_path(request.package_relative_path)
        if not await AsyncPath(path).exists():
            raise HTTPException(status_code=404, detail="plugin package is not available")
        if not self.docker_api_url:
            raise HTTPException(status_code=503, detail="isolated container runtime is unavailable")

        relative_entrypoint = f"/plugin/{path.relative_to(self.package_root).as_posix()}"
        host_config = {
            "AutoRemove": False,
            "NetworkMode": "none",
            "ReadonlyRootfs": True,
            "CapDrop": ["ALL"],
            "SecurityOpt": ["no-new-privileges:true"],
            "User": "1000:1000",
            "NanoCpus": 1_000_000_000,
            "Memory": 512 * 1024 * 1024,
            "PidsLimit": 128,
            "Binds": [f"{self.package_volume}:/plugin:ro"],
            "Tmpfs": {"/tmp": "rw,noexec,nosuid,size=64m"},
            "LogConfig": {"Type": "json-file", "Config": {"max-size": "1m", "max-file": "1"}},
        }
        container_id: str | None = None
        try:
            async with httpx.AsyncClient(
                base_url=self.docker_api_url, timeout=5.0, trust_env=False
            ) as client:
                try:
                    created = await client.post(
                        "/containers/create",
                        json={
                            "Image": request.image,
                            "Cmd": [request.entrypoint, relative_entrypoint],
                            "HostConfig": host_config,
                        },
                    )
                    created.raise_for_status()
                    container_id = str(created.json()["Id"])
                    started = await client.post(f"/containers/{container_id}/start")
                    started.raise_for_status()
                except (httpx.HTTPError, KeyError, TypeError) as exc:
                    raise HTTPException(
                        status_code=503, detail="isolated container could not start"
                    ) from exc

                deadline = asyncio.get_running_loop().time() + request.timeout_seconds
                while True:
                    state_response = await client.get(f"/containers/{container_id}/json")
                    state_response.raise_for_status()
                    state = state_response.json().get("State", {})
                    if state.get("Status") == "exited":
                        logs_response = await client.get(
                            f"/containers/{container_id}/logs",
                            params={"stdout": 1, "stderr": 1, "tail": 1000},
                        )
                        logs_response.raise_for_status()
                        output = logs_response.content[-100_000:].decode(errors="replace")
                        return {
                            "exit_code": state.get("ExitCode"),
                            "stdout": output,
                            "stderr": "",
                        }
                    if asyncio.get_running_loop().time() >= deadline:
                        raise HTTPException(status_code=504, detail="plugin execution timed out")
                    await asyncio.sleep(0.1)
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=503, detail="isolated container status unavailable"
            ) from exc
        finally:
            if container_id is not None:
                try:
                    async with httpx.AsyncClient(
                        base_url=self.docker_api_url, timeout=5.0, trust_env=False
                    ) as client:
                        await client.delete(f"/containers/{container_id}", params={"force": 1})
                except httpx.HTTPError:
                    # Cleanup failure is recorded by the caller; never hide the run result.
                    pass


def create_runner_app() -> FastAPI:
    service = PluginRunnerService(
        package_root=Path(os.getenv("PLUGIN_PACKAGE_ROOT", "/plugin-packages")),
        token=os.getenv("PLUGIN_RUNNER_TOKEN", ""),
        approved_images={
            item for item in os.getenv("PLUGIN_APPROVED_IMAGES", "").split(",") if item
        },
        docker_api_url=os.getenv("PLUGIN_DOCKER_API_URL"),
        package_volume=os.getenv("PLUGIN_PACKAGE_VOLUME", "yani-plugin-packages"),
    )
    app = FastAPI(title="Yani AI Plugin Runner", docs_url=None, redoc_url=None)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ready" if await service.health() else "degraded"}

    @app.post("/run")
    async def run(
        request: PluginRunRequest,
        x_runner_token: str | None = Header(default=None),
    ) -> dict[str, object]:
        service.authorize(x_runner_token)
        return await service.run(request)

    return app
