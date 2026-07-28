"""Construct the runnable Yani AI application."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from typing import cast

from fastapi import FastAPI

from yani_backend import __version__
from yani_backend.application.ai import ModelGateway, PromptBuilder, ResponseParser
from yani_backend.application.ai.exceptions import MissingProviderConfigurationError
from yani_backend.application.ai.providers import AIProvider
from yani_backend.application.execution import ExecutionManager, ExecutionPlanner, RunnerType
from yani_backend.application.execution.runners import DockerRunner, LocalRunner, MockRunner
from yani_backend.application.execution.runners.base import ExecutionRunner
from yani_backend.application.execution.security import PathGuard
from yani_backend.application.execution.validator import ExecutionValidator
from yani_backend.application.memory import (
    EmbeddingProvider,
    InMemoryVectorStore,
    MockEmbeddingProvider,
    OpenAICompatibleEmbeddingProvider,
    PgVectorStore,
)
from yani_backend.application.orchestrator import (
    ENGINEERING_SYSTEM_PROMPT,
    ConversationOrchestrator,
    IntentClassifier,
)
from yani_backend.application.ports.database import DatabaseLifecyclePort
from yani_backend.application.ports.security import AccessTokenServicePort, PasswordHasherPort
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
from yani_backend.infrastructure.ai import MockProvider, OpenAICompatibleProvider
from yani_backend.infrastructure.config import Settings, get_settings
from yani_backend.infrastructure.database import Database
from yani_backend.infrastructure.database.repositories import (
    SQLAlchemyConversationRepository,
    SQLAlchemyExecutionRepository,
    SQLAlchemyIdentityRepository,
    SQLAlchemyMemoryRepository,
    SQLAlchemyProjectRepository,
)
from yani_backend.infrastructure.logging import configure_logging
from yani_backend.infrastructure.security.jwt import PyJWTAccessTokenService
from yani_backend.infrastructure.security.password import PwdlibPasswordHasher
from yani_backend.presentation.api import ApiConfig, create_http_app


def create_app(
    settings: Settings | None = None,
    database: DatabaseLifecyclePort | None = None,
    access_token_service: AccessTokenServicePort | None = None,
    password_hasher: PasswordHasherPort | None = None,
) -> FastAPI:
    """Wire concrete adapters and return a configured FastAPI application."""
    resolved_settings = settings or get_settings()
    resolved_database = database or Database(
        resolved_settings.database_url,
        echo=resolved_settings.database_echo,
    )
    resolved_access_token_service = access_token_service or PyJWTAccessTokenService(
        secret_key=resolved_settings.jwt_secret_key.get_secret_value(),
        issuer=resolved_settings.jwt_issuer,
        audience=resolved_settings.jwt_audience,
        access_token_ttl=timedelta(minutes=resolved_settings.jwt_access_token_minutes),
    )
    resolved_password_hasher = password_hasher or PwdlibPasswordHasher()

    api_key = (
        resolved_settings.ai_api_key.get_secret_value()
        if resolved_settings.ai_api_key is not None
        else None
    )
    provider_name = resolved_settings.ai_provider
    if provider_name == "auto":
        provider_name = "openai_compatible" if api_key else "mock"
    if provider_name == "openai_compatible":
        if not api_key or not resolved_settings.ai_base_url or not resolved_settings.ai_model:
            raise MissingProviderConfigurationError(
                "AI_BASE_URL, AI_API_KEY, and AI_MODEL are required for openai_compatible"
            )
        provider: AIProvider = OpenAICompatibleProvider(
            base_url=resolved_settings.ai_base_url,
            api_key=api_key,
            timeout_seconds=resolved_settings.ai_timeout_seconds,
        )
        model = resolved_settings.ai_model
    else:
        provider = MockProvider()
        model = resolved_settings.ai_model or "mock-engineer-v1"
    gateway = ModelGateway(
        providers={provider.name: provider},
        provider_name=provider.name,
        model=model,
        max_output_tokens=resolved_settings.ai_max_output_tokens,
        temperature=resolved_settings.ai_temperature,
    )
    repository = SQLAlchemyConversationRepository(cast(Database, resolved_database))
    conversation_service = ConversationService(repository)
    message_service = MessageService(repository, history_limit=resolved_settings.ai_history_limit)
    context_service = ContextService(repository)
    identity_service = IdentityService(
        repository=SQLAlchemyIdentityRepository(cast(Database, resolved_database)),
        password_hasher=resolved_password_hasher,
        token_service=resolved_access_token_service,
        expires_in_seconds=resolved_settings.jwt_access_token_minutes * 60,
    )
    project_service = ProjectService(SQLAlchemyProjectRepository(cast(Database, resolved_database)))
    execution_repository = SQLAlchemyExecutionRepository(cast(Database, resolved_database))
    workspace_root = Path(resolved_settings.execution_workspace_root).resolve()
    execution_validator = ExecutionValidator(path_guard=PathGuard(workspace_root))
    execution_planner = ExecutionPlanner(validator=execution_validator)
    execution_service = ExecutionService(
        repository=execution_repository,
        planner=execution_planner,
        projects=project_service,
        conversations=conversation_service,
    )
    approval_service = ApprovalService(
        repository=execution_repository,
        execution=execution_service,
        planner=execution_planner,
    )
    runners: dict[RunnerType, ExecutionRunner] = {
        RunnerType.MOCK: MockRunner(),
        RunnerType.DOCKER: DockerRunner(
            image=resolved_settings.execution_docker_image,
            approved_images=tuple(resolved_settings.execution_approved_images),
        ),
        RunnerType.LOCAL: LocalRunner(enabled=resolved_settings.execution_local_enabled),
    }
    execution_manager = ExecutionManager(
        repository=execution_repository,
        validator=execution_validator,
        runners=runners,
        workspace_root=workspace_root,
        default_runner=RunnerType(resolved_settings.execution_runner),
    )
    memory_repository = SQLAlchemyMemoryRepository(cast(Database, resolved_database))
    if resolved_settings.embedding_provider == "openai_compatible":
        if api_key is None or resolved_settings.ai_base_url is None:
            raise MissingProviderConfigurationError(
                "AI_API_KEY and AI_BASE_URL are required for OpenAI-compatible embeddings"
            )
        embedding_provider: EmbeddingProvider = OpenAICompatibleEmbeddingProvider(
            base_url=resolved_settings.ai_base_url,
            api_key=api_key,
            model_name=resolved_settings.embedding_model,
            dimensions=resolved_settings.embedding_dimensions,
            timeout_seconds=resolved_settings.embedding_timeout_seconds,
        )
    else:
        embedding_provider = MockEmbeddingProvider(
            model_name=resolved_settings.embedding_model,
            dimensions=resolved_settings.embedding_dimensions,
        )
    vector_store = (
        InMemoryVectorStore(dimensions=resolved_settings.embedding_dimensions)
        if resolved_settings.app_env == "test" or resolved_settings.memory_vector_store == "memory"
        else PgVectorStore(resolved_database, dimensions=resolved_settings.embedding_dimensions)
    )
    memory_service = MemoryService(
        repository=memory_repository,
        embeddings=embedding_provider,
        vector_store=vector_store,
        require_confirmation=resolved_settings.memory_require_confirmation,
    )
    conversation_orchestrator = ConversationOrchestrator(
        conversations=conversation_service,
        messages=message_service,
        context=context_service,
        gateway=gateway,
        prompt_builder=PromptBuilder(
            system_prompt=ENGINEERING_SYSTEM_PROMPT,
            context_char_limit=resolved_settings.ai_context_char_limit,
        ),
        response_parser=ResponseParser(),
        intent_classifier=IntentClassifier(),
        learning_mode=resolved_settings.ai_learning_mode,
        memory=memory_service,
    )

    configure_logging(
        resolved_settings.log_level,
        format_name=resolved_settings.log_format,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            await execution_manager.shutdown()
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
        access_token_service=resolved_access_token_service,
        password_hasher=resolved_password_hasher,
        conversation_service=conversation_service,
        message_service=message_service,
        context_service=context_service,
        conversation_orchestrator=conversation_orchestrator,
        identity_service=identity_service,
        project_service=project_service,
        execution_service=execution_service,
        approval_service=approval_service,
        execution_manager=execution_manager,
        memory_service=memory_service,
        lifespan=lifespan,
    )
