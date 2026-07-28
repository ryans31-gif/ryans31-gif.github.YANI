"""Authentication transport contracts reserved for the auth milestone."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class RegistrationRequest(BaseModel):
    """Create a password-backed local account."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=5, max_length=320, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    display_name: str = Field(min_length=1, max_length=160)
    password: str = Field(min_length=10, max_length=256)


class RefreshTokenRequest(BaseModel):
    """Refresh-token request placeholder."""

    model_config = ConfigDict(extra="forbid")

    refresh_token: SecretStr


class TokenResponse(BaseModel):
    """Bearer token pair contract for future authentication orchestration."""

    model_config = ConfigDict(extra="forbid")

    access_token: str
    refresh_token: str | None = None
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(gt=0)


class SessionResponse(BaseModel):
    """Authenticated-session contract for future identity lookup."""

    model_config = ConfigDict(extra="forbid")

    subject: str
    roles: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
