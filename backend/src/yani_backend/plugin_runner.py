"""Entrypoint for the isolated plugin-runner service."""

import uvicorn

from yani_backend.application.plugins.runtime.runner_service import create_runner_app


def run() -> None:
    uvicorn.run(create_runner_app(), host="0.0.0.0", port=8090)


if __name__ == "__main__":
    run()
