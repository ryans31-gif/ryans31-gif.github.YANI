"""Application-owned contracts for token and password security."""

from typing import Protocol

from yani_backend.application.security import AccessTokenClaims, AuthPrincipal


class AccessTokenIssuerPort(Protocol):
    """Issue a signed access token for an authenticated principal."""

    def issue_access_token(self, principal: AuthPrincipal) -> str:
        """Return an encoded access token."""
        ...


class AccessTokenValidatorPort(Protocol):
    """Validate an encoded access token and expose trusted claims."""

    def validate_access_token(self, token: str) -> AccessTokenClaims:
        """Return claims or raise an application authentication error."""
        ...


class AccessTokenServicePort(AccessTokenIssuerPort, AccessTokenValidatorPort, Protocol):
    """Combined access-token contract used by authentication services."""


class PasswordHasherPort(Protocol):
    """Hash and verify passwords without exposing a hashing library."""

    def hash_password(self, password: str) -> str:
        """Return a self-describing password hash."""
        ...

    def verify_password(self, password: str, password_hash: str) -> bool:
        """Return whether a plaintext password matches a stored hash."""
        ...
