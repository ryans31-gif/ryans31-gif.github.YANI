"""Typed environment configuration."""

from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from ``YANI_*`` environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="YANI_",
        extra="ignore",
        populate_by_name=True,
    )

    app_name: str = "Yani AI API"
    app_env: Literal["development", "test", "staging", "production"] = "development"
    api_v1_prefix: str = "/api/v1"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_format: Literal["text", "json"] = "text"
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/yani"
    database_echo: bool = False
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    docs_enabled: bool = True
    jwt_secret_key: SecretStr = SecretStr("development-only-change-me-at-least-32-chars")
    jwt_issuer: str = "yani-ai"
    jwt_audience: str = "yani-ai-clients"
    jwt_access_token_minutes: int = Field(default=30, ge=1, le=1440)
    ai_provider: Literal["auto", "mock", "openai_compatible"] = Field(
        default="auto",
        validation_alias=AliasChoices("AI_PROVIDER", "YANI_AI_PROVIDER"),
    )
    ai_base_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices("AI_BASE_URL", "YANI_AI_BASE_URL"),
    )
    ai_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("AI_API_KEY", "YANI_AI_API_KEY"),
    )
    ai_model: str | None = Field(
        default=None,
        validation_alias=AliasChoices("AI_MODEL", "YANI_AI_MODEL"),
    )
    ai_timeout_seconds: float = Field(
        default=30.0,
        gt=0,
        le=300,
        validation_alias=AliasChoices("AI_TIMEOUT_SECONDS", "YANI_AI_TIMEOUT_SECONDS"),
    )
    ai_max_output_tokens: int = Field(
        default=2048,
        ge=1,
        le=32768,
        validation_alias=AliasChoices(
            "AI_MAX_OUTPUT_TOKENS",
            "YANI_AI_MAX_OUTPUT_TOKENS",
        ),
    )
    ai_temperature: float = Field(
        default=0.2,
        ge=0,
        le=2,
        validation_alias=AliasChoices("AI_TEMPERATURE", "YANI_AI_TEMPERATURE"),
    )
    ai_history_limit: int = Field(default=20, ge=1, le=200)
    ai_context_char_limit: int = Field(default=50000, ge=1000, le=1000000)
    ai_learning_mode: bool = False
    execution_runner: Literal["mock", "docker", "local"] = "mock"
    execution_workspace_root: str = "."
    execution_local_enabled: bool = False
    execution_docker_image: str = "yani-ai-backend:local"
    execution_approved_images: list[str] = Field(default_factory=lambda: ["yani-ai-backend:local"])
    execution_cpu_count: float = Field(default=1.0, gt=0, le=8)
    execution_memory_mb: int = Field(default=512, ge=64, le=8192)
    execution_process_count: int = Field(default=128, ge=16, le=1024)
    execution_output_bytes: int = Field(default=1_000_000, ge=1024, le=10_000_000)
    memory_vector_store: Literal["pgvector", "memory"] = "pgvector"
    embedding_provider: Literal["mock", "local", "openai_compatible"] = Field(
        default="mock",
        validation_alias=AliasChoices("EMBEDDING_PROVIDER", "YANI_EMBEDDING_PROVIDER"),
    )
    embedding_model: str = Field(
        default="yani-mock-embedding-v1",
        validation_alias=AliasChoices("EMBEDDING_MODEL", "YANI_EMBEDDING_MODEL"),
    )
    embedding_dimensions: int = Field(
        default=64,
        ge=8,
        le=4096,
        validation_alias=AliasChoices("EMBEDDING_DIMENSIONS", "YANI_EMBEDDING_DIMENSIONS"),
    )
    embedding_batch_size: int = Field(
        default=32,
        ge=1,
        le=256,
        validation_alias=AliasChoices("EMBEDDING_BATCH_SIZE", "YANI_EMBEDDING_BATCH_SIZE"),
    )
    embedding_timeout_seconds: float = Field(
        default=30.0,
        gt=0,
        le=300,
        validation_alias=AliasChoices(
            "EMBEDDING_TIMEOUT_SECONDS", "YANI_EMBEDDING_TIMEOUT_SECONDS"
        ),
    )
    memory_max_candidates: int = Field(default=50, ge=1, le=500)
    memory_max_selected: int = Field(default=12, ge=1, le=100)
    memory_max_tokens: int = Field(default=4000, ge=100, le=32000)
    knowledge_max_chunks: int = Field(default=20, ge=1, le=200)
    memory_recency_days: int = Field(default=180, ge=1, le=3650)
    memory_min_score: float = Field(default=0.05, ge=0, le=1)
    memory_allow_document_ingestion: bool = True
    memory_require_confirmation: bool = True
    memory_automatic_low_risk: bool = False
    memory_retention_days: int | None = Field(default=None, ge=1, le=3650)
    orchestration_max_tasks: int = Field(default=50, ge=1, le=500)
    orchestration_max_concurrent_agents: int = Field(default=3, ge=1, le=16)
    orchestration_max_model_requests: int = Field(default=8, ge=1, le=64)
    orchestration_max_duration_seconds: int = Field(default=1800, ge=10, le=86400)
    plugin_developer_mode: bool = Field(
        default=False,
        validation_alias=AliasChoices("PLUGIN_DEVELOPER_MODE", "YANI_PLUGIN_DEVELOPER_MODE"),
    )
    plugin_require_signatures: bool = Field(
        default=True,
        validation_alias=AliasChoices(
            "PLUGIN_REQUIRE_SIGNATURES", "YANI_PLUGIN_REQUIRE_SIGNATURES"
        ),
    )
    plugin_trusted_oidc_issuer: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "PLUGIN_TRUSTED_OIDC_ISSUER", "YANI_PLUGIN_TRUSTED_OIDC_ISSUER"
        ),
    )
    plugin_trusted_identity_subject: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "PLUGIN_TRUSTED_IDENTITY_SUBJECT", "YANI_PLUGIN_TRUSTED_IDENTITY_SUBJECT"
        ),
    )
    plugin_catalog_url: str | None = Field(
        default=None, validation_alias=AliasChoices("PLUGIN_CATALOG_URL", "YANI_PLUGIN_CATALOG_URL")
    )
    plugin_catalog_private_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "PLUGIN_CATALOG_PRIVATE_KEY", "YANI_PLUGIN_CATALOG_PRIVATE_KEY"
        ),
    )
    plugin_catalog_key_id: str = Field(
        default="yani-catalog-key",
        validation_alias=AliasChoices("PLUGIN_CATALOG_KEY_ID", "YANI_PLUGIN_CATALOG_KEY_ID"),
    )
    plugin_runner_url: str | None = Field(
        default=None, validation_alias=AliasChoices("PLUGIN_RUNNER_URL", "YANI_PLUGIN_RUNNER_URL")
    )
    plugin_container_image: str = Field(
        default="yani-plugin-runner:latest",
        validation_alias=AliasChoices("PLUGIN_CONTAINER_IMAGE", "YANI_PLUGIN_CONTAINER_IMAGE"),
    )
    plugin_redis_url: str | None = Field(
        default=None, validation_alias=AliasChoices("PLUGIN_REDIS_URL", "YANI_PLUGIN_REDIS_URL")
    )
    host: str = "0.0.0.0"
    port: int = Field(default=8000, ge=1, le=65535)

    @model_validator(mode="after")
    def reject_development_secret_in_production(self) -> "Settings":
        """Prevent an accidental production deployment with the scaffold secret."""
        secret = self.jwt_secret_key.get_secret_value()
        if self.app_env == "production" and (
            secret == "development-only-change-me-at-least-32-chars" or len(secret) < 32
        ):
            message = "YANI_JWT_SECRET_KEY must be a non-default value of at least 32 characters"
            raise ValueError(message)
        return self


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide immutable-by-convention settings instance."""
    return Settings()
