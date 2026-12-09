"""Construct the runnable Yani AI application."""

import base64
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
from yani_backend.application.operations.manager import OperationsManager
from yani_backend.application.orchestration.manager import OrchestrationManager
from yani_backend.application.orchestrator import (
    ENGINEERING_SYSTEM_PROMPT,
    ConversationOrchestrator,
    IntentClassifier,
)
from yani_backend.application.plugins.catalog import CatalogSigner
from yani_backend.application.plugins.manager import PluginManager
from yani_backend.application.plugins.redis_event_bus import RedisPluginEventBus
from yani_backend.application.plugins.signing import SigningPolicyConfig, SigstoreVerifier
from yani_backend.application.ports.database import DatabaseLifecyclePort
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
from yani_backend.application.storage import (
    AwsS3Storage,
    LocalObjectStorage,
    MockObjectStorage,
    ObjectStorage,
)
from yani_backend.infrastructure.ai import MockProvider, OllamaProvider, OpenAICompatibleProvider
from yani_backend.infrastructure.config import Settings, get_settings
from yani_backend.infrastructure.database import Database
from yani_backend.infrastructure.database.repositories import (
    SQLAlchemyConversationRepository,
    SQLAlchemyExecutionRepository,
    SQLAlchemyIdentityRepository,
    SQLAlchemyMemoryRepository,
    SQLAlchemyOperationsRepository,
    SQLAlchemyOrchestrationRepository,
    SQLAlchemyPluginRepository,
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
    provider: AIProvider
    if provider_name == "ollama":
        if not resolved_settings.ai_model:
            raise MissingProviderConfigurationError("AI_MODEL is required for ollama")
        provider = OllamaProvider(
            base_url=resolved_settings.ai_base_url or "http://ollama:11434/v1",
            model=resolved_settings.ai_model,
            timeout_seconds=resolved_settings.ai_timeout_seconds,
        )
        model = resolved_settings.ai_model
    elif provider_name == "openai_compatible":
        if not api_key or not resolved_settings.ai_base_url or not resolved_settings.ai_model:
            raise MissingProviderConfigurationError(
                "AI_BASE_URL, AI_API_KEY, and AI_MODEL are required for openai_compatible"
            )
        provider = OpenAICompatibleProvider(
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
    orchestration_manager = OrchestrationManager(
        repository=SQLAlchemyOrchestrationRepository(cast(Database, resolved_database)),
        maximum_tasks=resolved_settings.orchestration_max_tasks,
        maximum_concurrent_agents=resolved_settings.orchestration_max_concurrent_agents,
        maximum_duration_seconds=resolved_settings.orchestration_max_duration_seconds,
        gateway=gateway,
    )
    plugin_signing_policy = SigningPolicyConfig(
        require_signature=resolved_settings.plugin_require_signatures,
        developer_mode=resolved_settings.plugin_developer_mode,
        trusted_issuers=(
            (resolved_settings.plugin_trusted_oidc_issuer,)
            if resolved_settings.plugin_trusted_oidc_issuer
            else ()
        ),
        trusted_subjects=(
            (resolved_settings.plugin_trusted_identity_subject,)
            if resolved_settings.plugin_trusted_identity_subject
            else ()
        ),
    )
    plugin_event_bus = None
    redis_client = None
    if resolved_settings.plugin_redis_url:
        from redis.asyncio import Redis

        redis_client = Redis.from_url(resolved_settings.plugin_redis_url, decode_responses=False)
        plugin_event_bus = RedisPluginEventBus(
            cast(Database, resolved_database),
            redis_client,
            environment=resolved_settings.app_env,
        )
    plugin_manager = PluginManager(
        SQLAlchemyPluginRepository(cast(Database, resolved_database)),
        package_root=workspace_root / ".yani" / "plugins",
        signing_policy=plugin_signing_policy,
        verifier=SigstoreVerifier(plugin_signing_policy),
        container_image=resolved_settings.plugin_container_image,
        runner_url=resolved_settings.plugin_runner_url,
        runner_token=(
            resolved_settings.plugin_runner_token.get_secret_value()
            if resolved_settings.plugin_runner_token
            else None
        ),
        event_bus=plugin_event_bus,
    )
    catalog_signer = None
    if resolved_settings.plugin_catalog_private_key is not None:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        key_value = resolved_settings.plugin_catalog_private_key.get_secret_value()
        try:
            if key_value.startswith("-----BEGIN"):
                private_key = serialization.load_pem_private_key(
                    key_value.encode("utf-8"), password=None
                )
            else:
                private_key = Ed25519PrivateKey.from_private_bytes(
                    base64.b64decode(key_value, validate=True)
                )
        except Exception as exc:
            raise ValueError("PLUGIN_CATALOG_PRIVATE_KEY is not a valid Ed25519 key") from exc
        catalog_signer = CatalogSigner(private_key, resolved_settings.plugin_catalog_key_id)
    plugin_catalog_service = PluginCatalogService(catalog_signer)
    operations_manager = OperationsManager(strategy=resolved_settings.deployment_strategy)
    operations_repository = SQLAlchemyOperationsRepository(cast(Database, resolved_database))
    object_storage: ObjectStorage
    if resolved_settings.object_storage_provider == "s3":
        object_storage = AwsS3Storage(
            bucket=resolved_settings.object_storage_bucket,
            region=resolved_settings.object_storage_region,
            kms_key_id=resolved_settings.object_storage_kms_key_id or "",
            environment=resolved_settings.app_env,
            prefix=resolved_settings.object_storage_prefix,
            max_upload_bytes=resolved_settings.object_storage_max_upload_bytes,
            endpoint_url=resolved_settings.object_storage_endpoint,
        )
    elif resolved_settings.object_storage_provider == "mock":
        object_storage = MockObjectStorage(Path(resolved_settings.object_storage_root))
    else:
        object_storage = LocalObjectStorage(Path(resolved_settings.object_storage_root))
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
            await orchestration_manager.initialize()
            yield
        finally:
            await orchestration_manager.shutdown()
            await execution_manager.shutdown()
            if redis_client is not None:
                await redis_client.aclose()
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
        orchestration_manager=orchestration_manager,
        plugin_manager=plugin_manager,
        plugin_catalog_service=plugin_catalog_service,
        operations_manager=operations_manager,
        operations_repository=operations_repository,
        object_storage=object_storage,
        lifespan=lifespan,
    )
