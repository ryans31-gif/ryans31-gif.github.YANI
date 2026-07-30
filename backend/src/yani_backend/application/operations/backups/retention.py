"""Retention policy contract for backup records."""

from datetime import UTC, datetime


def expired(expires_at: datetime | None, *, now: datetime | None = None) -> bool:
    return expires_at is not None and expires_at <= (now or datetime.now(UTC))
