"""HTTP dependency wiring."""

from typing import Annotated, cast
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer

from yani_backend.application.errors import AuthenticationError
from yani_backend.application.execution.manager import ExecutionManager
from yani_backend.application.operations.manager import OperationsManager
from yani_backend.application.orchestration.manager import OrchestrationManager
from yani_backend.application.orchestrator import ConversationOrchestrator
from yani_backend.application.plugins.manager import PluginManager
from yani_backend.application.ports.security import (
    AccessTokenServicePort,
    PasswordHasherPort,
)
from yani_backend.application.security import AuthPrincipal
from yani_backend.application.services import (
    ApprovalService,
    ContextService,
    ConversationService,
    ExecutionService,
    IdentityService,
    MessageService,
    ProjectService,
    ReadinessService,
)
from yani_backend.application.services.memory_service import MemoryService
from yani_backend.application.services.plugin_catalog_service import PluginCatalogService
from yani_backend.infrastructure.database.repositories.operations import (
    SQLAlchemyOperationsRepository,
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")


def get_readiness_service(request: Request) -> ReadinessService:
    """Resolve the pre-wired readiness service for a request."""
    return cast(ReadinessService, request.app.state.readiness_service)


def get_access_token_service(request: Request) -> AccessTokenServicePort:
    """Resolve the configured JWT service from the composition root."""
    return cast(AccessTokenServicePort, request.app.state.access_token_service)


def get_password_hasher(request: Request) -> PasswordHasherPort:
    """Resolve the configured password hasher from the composition root."""
    return cast(PasswordHasherPort, request.app.state.password_hasher)


def get_current_principal(
    token: Annotated[str, Depends(oauth2_scheme)],
    token_service: Annotated[AccessTokenServicePort, Depends(get_access_token_service)],
) -> AuthPrincipal:
    """Validate a bearer token and expose its trusted principal."""
    return token_service.validate_access_token(token).principal


def get_current_user_id(
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
) -> UUID:
    try:
        return UUID(principal.subject)
    except ValueError as exc:
        raise AuthenticationError("Access token subject is not a valid user identifier") from exc


def get_conversation_service(request: Request) -> ConversationService:
    return cast(ConversationService, request.app.state.conversation_service)


def get_message_service(request: Request) -> MessageService:
    return cast(MessageService, request.app.state.message_service)


def get_context_service(request: Request) -> ContextService:
    return cast(ContextService, request.app.state.context_service)


def get_conversation_orchestrator(request: Request) -> ConversationOrchestrator:
    return cast(ConversationOrchestrator, request.app.state.conversation_orchestrator)


def get_identity_service(request: Request) -> IdentityService:
    return cast(IdentityService, request.app.state.identity_service)


def get_project_service(request: Request) -> ProjectService:
    return cast(ProjectService, request.app.state.project_service)


def get_execution_service(request: Request) -> ExecutionService:
    return cast(ExecutionService, request.app.state.execution_service)


def get_approval_service(request: Request) -> ApprovalService:
    return cast(ApprovalService, request.app.state.approval_service)


def get_execution_manager(request: Request) -> ExecutionManager:
    return cast(ExecutionManager, request.app.state.execution_manager)


def get_memory_service(request: Request) -> MemoryService:
    return cast(MemoryService, request.app.state.memory_service)


def get_orchestration_manager(request: Request) -> OrchestrationManager:
    return cast(OrchestrationManager, request.app.state.orchestration_manager)


def get_plugin_manager(request: Request) -> PluginManager:
    return cast(PluginManager, request.app.state.plugin_manager)


def get_plugin_catalog_service(request: Request) -> PluginCatalogService:
    return cast(PluginCatalogService, request.app.state.plugin_catalog_service)


def get_operations_manager(request: Request) -> OperationsManager:
    return cast(OperationsManager, request.app.state.operations_manager)


def get_operations_repository(request: Request) -> SQLAlchemyOperationsRepository:
    return cast(SQLAlchemyOperationsRepository, request.app.state.operations_repository)
