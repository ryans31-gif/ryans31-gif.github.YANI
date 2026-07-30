"""FastAPI presentation adapter construction."""

from dataclasses import dataclass

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.types import Lifespan

from yani_backend.application.execution.manager import ExecutionManager
from yani_backend.application.operations.manager import OperationsManager
from yani_backend.application.orchestration.manager import OrchestrationManager
from yani_backend.application.orchestrator import ConversationOrchestrator
from yani_backend.application.plugins.manager import PluginManager
from yani_backend.application.ports.security import AccessTokenServicePort, PasswordHasherPort
from yani_backend.application.services import (
    ApprovalService,
    ContextService,
    ConversationService,
    ExecutionService,
    IdentityService,
    MessageService,
    PluginCatalogService,
    ProjectService,
    ReadinessService,
)
from yani_backend.application.services.memory_service import MemoryService
from yani_backend.application.storage.base import ObjectStorage
from yani_backend.infrastructure.database.repositories.operations import (
    SQLAlchemyOperationsRepository,
)
from yani_backend.presentation.api.errors import register_exception_handlers
from yani_backend.presentation.api.middleware import RequestIdMiddleware
from yani_backend.presentation.api.routers import api_router


@dataclass(frozen=True, slots=True)
class ApiConfig:
    """Framework-facing configuration supplied by the composition root."""

    title: str
    version: str
    api_prefix: str
    cors_origins: tuple[str, ...]
    docs_enabled: bool


def create_http_app(
    *,
    config: ApiConfig,
    readiness_service: ReadinessService,
    access_token_service: AccessTokenServicePort,
    password_hasher: PasswordHasherPort,
    conversation_service: ConversationService,
    message_service: MessageService,
    context_service: ContextService,
    conversation_orchestrator: ConversationOrchestrator,
    identity_service: IdentityService,
    project_service: ProjectService,
    execution_service: ExecutionService,
    approval_service: ApprovalService,
    execution_manager: ExecutionManager,
    memory_service: MemoryService,
    orchestration_manager: OrchestrationManager,
    plugin_manager: PluginManager,
    plugin_catalog_service: PluginCatalogService,
    operations_manager: OperationsManager,
    operations_repository: SQLAlchemyOperationsRepository,
    object_storage: ObjectStorage | None = None,
    lifespan: Lifespan[FastAPI],
) -> FastAPI:
    """Create the HTTP adapter from already-wired application dependencies."""
    docs_url = "/docs" if config.docs_enabled else None
    redoc_url = "/redoc" if config.docs_enabled else None
    openapi_url = "/openapi.json" if config.docs_enabled else None
    app = FastAPI(
        title=config.title,
        version=config.version,
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
        lifespan=lifespan,
    )
    app.state.readiness_service = readiness_service
    app.state.access_token_service = access_token_service
    app.state.password_hasher = password_hasher
    app.state.conversation_service = conversation_service
    app.state.message_service = message_service
    app.state.context_service = context_service
    app.state.conversation_orchestrator = conversation_orchestrator
    app.state.identity_service = identity_service
    app.state.project_service = project_service
    app.state.execution_service = execution_service
    app.state.approval_service = approval_service
    app.state.execution_manager = execution_manager
    app.state.memory_service = memory_service
    app.state.orchestration_manager = orchestration_manager
    app.state.plugin_manager = plugin_manager
    app.state.plugin_catalog_service = plugin_catalog_service
    app.state.operations_manager = operations_manager
    app.state.operations_repository = operations_repository
    app.state.object_storage = object_storage

    register_exception_handlers(app)

    if config.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(config.cors_origins),
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    app.add_middleware(RequestIdMiddleware)

    app.include_router(api_router, prefix=config.api_prefix)
    return app
