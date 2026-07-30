"""Bounded retry policy."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    max_attempts: int = 3
    backoff_seconds: float = 1.0

    def allows(self, attempt: int) -> bool:
        return attempt < self.max_attempts
