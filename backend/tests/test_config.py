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
