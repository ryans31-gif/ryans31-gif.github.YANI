"""Construct the runnable Yani AI application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from yani_backend import __version__
from yani_backend.application.ports.database import DatabaseLifecyclePort
from yani_backend.application.services import ReadinessService
from yani_backend.infrastructure.config import Settings, get_settings
from yani_backend.infrastructure.database import Database
from yani_backend.infrastructure.logging import configure_logging
from yani_backend.presentation.api import ApiConfig, create_http_app


def create_app(
    settings: Settings | None = None,
    database: DatabaseLifecyclePort | None = None,
) -> FastAPI:
    """Wire concrete adapters and return a configured FastAPI application."""
    resolved_settings = settings or get_settings()
    resolved_database = database or Database(
        resolved_settings.database_url,
        echo=resolved_settings.database_echo,
    )

    configure_logging(resolved_settings.log_level)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            await resolved_database.dispose()

    api_config = ApiConfig(
        title=resolved_settings.app_name,
        version=__version__,
        api_prefix=resolved_settings.api_v1_prefix,
        cors_origins=tuple(resolved_settings.cors_origins),
        docs_enabled=resolved_settings.docs_enabled,
    )
    readiness_service = ReadinessService(database=resolved_database)
    return create_http_app(
        config=api_config,
        readiness_service=readiness_service,
        lifespan=lifespan,
    )
