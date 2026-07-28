"""Focused unit tests for the PyJWT access-token adapter."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from yani_backend.application.errors import (
    ExpiredAccessTokenError,
    InvalidAccessTokenError,
)
from yani_backend.application.security import AuthPrincipal
from yani_backend.infrastructure.security.jwt import PyJWTAccessTokenService

_SECRET = "a-production-secret-must-be-long-and-random"
_ISSUER = "https://auth.yani.test"
_AUDIENCE = "yani-api"


def _now() -> datetime:
    return datetime.now(UTC)


def _service(
    *,
    clock: Callable[[], datetime] = _now,
) -> PyJWTAccessTokenService:
    return PyJWTAccessTokenService(
        secret_key=_SECRET,
        issuer=_ISSUER,
        audience=_AUDIENCE,
        access_token_ttl=timedelta(minutes=20),
        token_id_factory=lambda: "token-id-123",
        clock=clock,
    )


def test_access_token_round_trip_preserves_required_claims() -> None:
    issued_at = datetime.now(UTC).replace(microsecond=0)
    service = _service(clock=lambda: issued_at)
    principal = AuthPrincipal(
        subject="user-123",
        roles=frozenset({"member", "owner"}),
        permissions=frozenset({"project:read", "project:write"}),
    )

    encoded = service.issue_access_token(principal)
    claims = service.validate_access_token(encoded)
    raw_claims = jwt.decode(
        encoded,
        _SECRET,
        algorithms=["HS256"],
        audience=_AUDIENCE,
        issuer=_ISSUER,
    )

    assert set(raw_claims) == {
        "sub",
        "iss",
        "aud",
        "iat",
        "exp",
        "jti",
        "roles",
        "permissions",
    }
    assert claims.principal == principal
    assert claims.issuer == _ISSUER
    assert claims.audience == _AUDIENCE
    assert claims.issued_at == issued_at
    assert claims.expires_at == issued_at + timedelta(minutes=20)
    assert claims.token_id == "token-id-123"


def test_expired_token_maps_to_application_authentication_error() -> None:
    old_time = datetime.now(UTC) - timedelta(hours=1)
    service = _service(clock=lambda: old_time)
    encoded = service.issue_access_token(AuthPrincipal(subject="user-123"))

    with pytest.raises(ExpiredAccessTokenError) as raised:
        service.validate_access_token(encoded)

    assert isinstance(raised.value.__cause__, jwt.ExpiredSignatureError)


def test_invalid_signature_maps_to_application_authentication_error() -> None:
    encoded = _service().issue_access_token(AuthPrincipal(subject="user-123"))
    other_service = PyJWTAccessTokenService(
        secret_key="a-different-production-secret-that-is-random",
        issuer=_ISSUER,
        audience=_AUDIENCE,
    )

    with pytest.raises(InvalidAccessTokenError) as raised:
        other_service.validate_access_token(encoded)

    assert isinstance(raised.value.__cause__, jwt.InvalidTokenError)


def test_signed_token_with_malformed_grants_is_rejected() -> None:
    now = datetime.now(UTC)
    encoded = jwt.encode(
        {
            "sub": "user-123",
            "iss": _ISSUER,
            "aud": _AUDIENCE,
            "iat": now,
            "exp": now + timedelta(minutes=5),
            "jti": "token-id-123",
            "roles": "owner",
            "permissions": [],
        },
        _SECRET,
        algorithm="HS256",
    )

    with pytest.raises(InvalidAccessTokenError):
        _service().validate_access_token(encoded)
