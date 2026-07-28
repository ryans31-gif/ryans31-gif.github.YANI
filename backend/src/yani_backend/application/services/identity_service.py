"""Identity registration and password authentication use cases."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from yani_backend.application.errors import AuthenticationError, ResourceConflictError
from yani_backend.application.ports.security import AccessTokenServicePort, PasswordHasherPort
from yani_backend.application.security import AuthPrincipal


@dataclass(frozen=True, slots=True)
class IdentityRecord:
    id: UUID
    email: str
    display_name: str | None
    password_hash: str | None
    is_active: bool


class IdentityRepositoryPort(Protocol):
    async def get_by_email(self, email: str) -> IdentityRecord | None: ...

    async def create_user(
        self,
        *,
        email: str,
        display_name: str | None,
        password_hash: str,
    ) -> IdentityRecord: ...


@dataclass(frozen=True, slots=True)
class IssuedSession:
    access_token: str
    expires_in: int


class IdentityService:
    def __init__(
        self,
        *,
        repository: IdentityRepositoryPort,
        password_hasher: PasswordHasherPort,
        token_service: AccessTokenServicePort,
        expires_in_seconds: int,
    ) -> None:
        self._repository = repository
        self._password_hasher = password_hasher
        self._token_service = token_service
        self._expires_in_seconds = expires_in_seconds

    async def register(
        self,
        *,
        email: str,
        display_name: str | None,
        password: str,
    ) -> IssuedSession:
        normalized_email = email.strip().lower()
        if await self._repository.get_by_email(normalized_email) is not None:
            raise ResourceConflictError("An account with that email already exists")
        identity = await self._repository.create_user(
            email=normalized_email,
            display_name=display_name.strip() if display_name else None,
            password_hash=self._password_hasher.hash_password(password),
        )
        return self._issue(identity)

    async def authenticate(self, *, email: str, password: str) -> IssuedSession:
        identity = await self._repository.get_by_email(email.strip().lower())
        if (
            identity is None
            or not identity.is_active
            or identity.password_hash is None
            or not self._password_hasher.verify_password(password, identity.password_hash)
        ):
            raise AuthenticationError("Invalid email or password")
        return self._issue(identity)

    def _issue(self, identity: IdentityRecord) -> IssuedSession:
        token = self._token_service.issue_access_token(
            AuthPrincipal(subject=str(identity.id), roles=frozenset({"member"}))
        )
        return IssuedSession(access_token=token, expires_in=self._expires_in_seconds)
