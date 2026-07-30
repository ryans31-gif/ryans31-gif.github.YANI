"""Trace identifiers shared by HTTP and background-job adapters."""

from contextvars import ContextVar
from uuid import uuid4

_trace_id: ContextVar[str | None] = ContextVar("yani_trace_id", default=None)


def current_trace_id() -> str:
    value = _trace_id.get()
    if value is None:
        value = uuid4().hex
        _trace_id.set(value)
    return value


def set_trace_id(value: str | None = None) -> str:
    resolved = value or uuid4().hex
    _trace_id.set(resolved)
    return resolved
