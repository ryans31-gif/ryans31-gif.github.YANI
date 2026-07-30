"""Runtime configuration safety contracts."""

import pytest
from pydantic import SecretStr, ValidationError

from yani_backend.infrastructure.config import Settings


def test_production_rejects_default_jwt_secret() -> None:
    with pytest.raises(ValidationError, match="YANI_JWT_SECRET_KEY"):
        Settings(app_env="production")


def test_production_accepts_strong_non_default_jwt_secret() -> None:
    settings = Settings(
        app_env="production",
        jwt_secret_key=SecretStr("a-unique-production-secret-with-ample-entropy"),
    )

    assert settings.jwt_secret_key.get_secret_value().startswith("a-unique")


def test_production_rejects_http_public_url() -> None:
    with pytest.raises(ValidationError, match="PUBLIC_URL"):
        Settings(
            app_env="production",
            jwt_secret_key=SecretStr("a-unique-production-secret-with-ample-entropy"),
            public_url="http://example.test",
        )


def test_production_requires_explicit_mock_opt_in() -> None:
    with pytest.raises(ValidationError, match="mock AI provider"):
        Settings(
            app_env="production",
            jwt_secret_key=SecretStr("a-unique-production-secret-with-ample-entropy"),
            ai_provider="mock",
        )
