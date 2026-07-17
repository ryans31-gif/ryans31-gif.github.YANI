"""Console entry point for the Yani AI backend."""

import uvicorn

from yani_backend.infrastructure.config import get_settings


def run() -> None:
    """Start the API using settings from the environment."""
    settings = get_settings()
    uvicorn.run(
        "yani_backend.bootstrap:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        reload=settings.app_env == "development",
    )


__all__ = ["run"]
