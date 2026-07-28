"""Request-scoped application context with no framework dependencies."""

from contextvars import ContextVar, Token

_request_id: ContextVar[str | None] = ContextVar("request_id", default=None)


def get_request_id() -> str | None:
    """Return the correlation identifier bound to the current execution context."""
    return _request_id.get()


def set_request_id(request_id: str) -> Token[str | None]:
    """Bind a correlation identifier and return the token needed to restore context."""
    return _request_id.set(request_id)


def reset_request_id(token: Token[str | None]) -> None:
    """Restore the request context represented by ``token``."""
    _request_id.reset(token)
