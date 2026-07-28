"""PyJWT access-token adapter."""

from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from typing import Final
from uuid import uuid4

import jwt

from yani_backend.application.errors import (
    AccessTokenIssuanceError,
    ExpiredAccessTokenError,
    InvalidAccessTokenError,
)
from yani_backend.application.security import AccessTokenClaims, AuthPrincipal

_ALGORITHM: Final = "HS256"
_REQUIRED_CLAIMS: Final = (
    "sub",
    "iss",
    "aud",
    "iat",
    "exp",
    "jti",
    "roles",
    "permissions",
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _new_token_id() -> str:
    return str(uuid4())


class PyJWTAccessTokenService:
    """Issue and validate HMAC-SHA256 JWT access tokens."""

    def __init__(
        self,
        *,
        secret_key: str,
        issuer: str,
        audience: str,
        access_token_ttl: timedelta = timedelta(minutes=15),
        leeway: timedelta = timedelta(0),
        clock: Callable[[], datetime] = _utc_now,
        token_id_factory: Callable[[], str] = _new_token_id,
    ) -> None:
        if not secret_key:
            raise ValueError("secret_key must not be empty")
        if not issuer.strip():
            raise ValueError("issuer must not be empty")
        if not audience.strip():
            raise ValueError("audience must not be empty")
        if access_token_ttl <= timedelta(0):
            raise ValueError("access_token_ttl must be positive")
        if leeway < timedelta(0):
            raise ValueError("leeway must not be negative")

        self._secret_key = secret_key
        self._issuer = issuer.strip()
        self._audience = audience.strip()
        self._access_token_ttl = access_token_ttl
        self._leeway = leeway
        self._clock = clock
        self._token_id_factory = token_id_factory

    def issue_access_token(self, principal: AuthPrincipal) -> str:
        """Issue an access token containing identity and authorization claims."""
        issued_at = self._clock()
        if issued_at.tzinfo is None or issued_at.utcoffset() is None:
            raise ValueError("clock must return a timezone-aware datetime")
        issued_at = issued_at.astimezone(UTC)

        token_id = self._token_id_factory().strip()
        if not token_id:
            raise ValueError("token_id_factory must return a non-empty string")

        payload: dict[str, object] = {
            "sub": principal.subject,
            "iss": self._issuer,
            "aud": self._audience,
            "iat": issued_at,
            "exp": issued_at + self._access_token_ttl,
            "jti": token_id,
            "roles": sorted(principal.roles),
            "permissions": sorted(principal.permissions),
        }
        try:
            return jwt.encode(payload, self._secret_key, algorithm=_ALGORITHM)
        except jwt.PyJWTError as exc:
            raise AccessTokenIssuanceError() from exc

    def validate_access_token(self, token: str) -> AccessTokenClaims:
        """Validate signature and registered claims, then return typed claims."""
        if not token.strip():
            raise InvalidAccessTokenError()

        try:
            payload = jwt.decode(
                token,
                self._secret_key,
                algorithms=[_ALGORITHM],
                audience=self._audience,
                issuer=self._issuer,
                leeway=self._leeway,
                options={
                    "require": list(_REQUIRED_CLAIMS),
                    "strict_aud": True,
                    "verify_jti": True,
                    "verify_sub": True,
                },
            )
        except jwt.ExpiredSignatureError as exc:
            raise ExpiredAccessTokenError() from exc
        except jwt.InvalidTokenError as exc:
            raise InvalidAccessTokenError() from exc

        try:
            return self._to_claims(payload)
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise InvalidAccessTokenError() from exc

    @staticmethod
    def _to_claims(payload: Mapping[str, object]) -> AccessTokenClaims:
        return AccessTokenClaims(
            subject=_required_string(payload, "sub"),
            issuer=_required_string(payload, "iss"),
            audience=_required_string(payload, "aud"),
            issued_at=_numeric_date(payload, "iat"),
            expires_at=_numeric_date(payload, "exp"),
            token_id=_required_string(payload, "jti"),
            roles=_string_set(payload, "roles"),
            permissions=_string_set(payload, "permissions"),
        )


def _required_string(payload: Mapping[str, object], claim: str) -> str:
    value = payload[claim]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{claim} must be a non-empty string")
    return value


def _numeric_date(payload: Mapping[str, object], claim: str) -> datetime:
    value = payload[claim]
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{claim} must be an integer NumericDate")
    return datetime.fromtimestamp(value, tz=UTC)


def _string_set(payload: Mapping[str, object], claim: str) -> frozenset[str]:
    value = payload[claim]
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ValueError(f"{claim} must be a list of strings")
    return frozenset(value)
