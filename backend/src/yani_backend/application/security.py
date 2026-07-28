"""Library-free authentication values shared by application services."""

from dataclasses import dataclass, field
from datetime import datetime


def _normalize_grants(values: frozenset[str], *, field_name: str) -> frozenset[str]:
    normalized = frozenset(value.strip() for value in values)
    if any(not value for value in normalized):
        raise ValueError(f"{field_name} must contain non-empty strings")
    return normalized


def _require_aware(value: datetime, *, field_name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field_name} must be timezone-aware")


@dataclass(frozen=True, slots=True)
class AuthPrincipal:
    """Authenticated actor and the grants carried for that actor."""

    subject: str
    roles: frozenset[str] = field(default_factory=frozenset)
    permissions: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        subject = self.subject.strip()
        if not subject:
            raise ValueError("subject must not be empty")

        object.__setattr__(self, "subject", subject)
        object.__setattr__(self, "roles", _normalize_grants(self.roles, field_name="roles"))
        object.__setattr__(
            self,
            "permissions",
            _normalize_grants(self.permissions, field_name="permissions"),
        )


@dataclass(frozen=True, slots=True)
class AccessTokenClaims:
    """Validated access-token claims, independent of any JWT implementation."""

    subject: str
    issuer: str
    audience: str
    issued_at: datetime
    expires_at: datetime
    token_id: str
    roles: frozenset[str] = field(default_factory=frozenset)
    permissions: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        subject = self.subject.strip()
        issuer = self.issuer.strip()
        audience = self.audience.strip()
        token_id = self.token_id.strip()
        for field_name, value in (
            ("subject", subject),
            ("issuer", issuer),
            ("audience", audience),
            ("token_id", token_id),
        ):
            if not value:
                raise ValueError(f"{field_name} must not be empty")

        _require_aware(self.issued_at, field_name="issued_at")
        _require_aware(self.expires_at, field_name="expires_at")
        if self.expires_at <= self.issued_at:
            raise ValueError("expires_at must be later than issued_at")

        object.__setattr__(self, "subject", subject)
        object.__setattr__(self, "issuer", issuer)
        object.__setattr__(self, "audience", audience)
        object.__setattr__(self, "token_id", token_id)
        object.__setattr__(self, "roles", _normalize_grants(self.roles, field_name="roles"))
        object.__setattr__(
            self,
            "permissions",
            _normalize_grants(self.permissions, field_name="permissions"),
        )

    @property
    def principal(self) -> AuthPrincipal:
        """Return the actor represented by these validated claims."""
        return AuthPrincipal(
            subject=self.subject,
            roles=self.roles,
            permissions=self.permissions,
        )
