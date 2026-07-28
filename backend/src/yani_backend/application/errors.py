"""Application-owned errors exposed across architectural boundaries."""

from typing import ClassVar


class ApplicationError(Exception):
    """Base error for failures the application can intentionally expose."""

    code: ClassVar[str] = "application_error"

    def __init__(self, detail: str = "Application error") -> None:
        self.detail = detail
        super().__init__(detail)


class AuthenticationError(ApplicationError):
    """Base error for authentication failures."""

    code = "authentication_failed"

    def __init__(self, detail: str = "Authentication failed") -> None:
        super().__init__(detail)


class InvalidAccessTokenError(AuthenticationError):
    """Raised when an access token cannot be trusted or parsed."""

    code = "invalid_access_token"

    def __init__(self, detail: str = "Invalid access token") -> None:
        super().__init__(detail)


class ExpiredAccessTokenError(AuthenticationError):
    """Raised when an otherwise valid access token is no longer current."""

    code = "expired_access_token"

    def __init__(self, detail: str = "Access token has expired") -> None:
        super().__init__(detail)


class AccessTokenIssuanceError(AuthenticationError):
    """Raised when the configured token signer cannot issue an access token."""

    code = "access_token_issuance_failed"

    def __init__(self, detail: str = "Access token could not be issued") -> None:
        super().__init__(detail)


class FeatureUnavailableError(ApplicationError):
    """Raised by API stubs whose application capability is not implemented."""

    code = "feature_unavailable"

    def __init__(self, feature: str) -> None:
        normalized_feature = feature.strip() or "Feature"
        self.feature = normalized_feature
        super().__init__(f"{normalized_feature} is not available yet")


class ResourceNotFoundError(ApplicationError):
    """Raised when an application resource cannot be located."""

    code = "resource_not_found"

    def __init__(self, resource: str, identifier: str) -> None:
        self.resource = resource
        self.identifier = identifier
        super().__init__(f"{resource} '{identifier}' was not found")


class ResourceConflictError(ApplicationError):
    """Raised when an operation conflicts with current resource state."""

    code = "resource_conflict"

    def __init__(self, detail: str = "The resource conflicts with existing state") -> None:
        super().__init__(detail)
