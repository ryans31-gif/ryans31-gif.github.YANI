"""Content-based secret detection used before persistence or indexing."""

import re

_ASSIGNMENT = re.compile(
    r"(?i)((?:['\"]?\b(?:password|passwd|secret|api[_-]?key|access[_-]?token|"
    r"refresh[_-]?token|database[_-]?url|private[_-]?key)\b['\"]?\s*[:=]\s*))"
    r"['\"]?[^\s,;\"'}]+"
)
_BEARER = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{12,}")
_JWT = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b")
_PRIVATE_KEY = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
_GITHUB = re.compile(r"\bgh[ps]_[A-Za-z0-9]{20,}\b")
_AWS_ACCESS_KEY = re.compile(r"\bAKIA[0-9A-Z]{16}\b")


def contains_secret(value: str) -> bool:
    return bool(
        _ASSIGNMENT.search(value)
        or _BEARER.search(value)
        or _JWT.search(value)
        or _PRIVATE_KEY.search(value)
        or _GITHUB.search(value)
        or _AWS_ACCESS_KEY.search(value)
    )


def redact_secrets(value: str) -> str:
    redacted = _ASSIGNMENT.sub(lambda match: f"{match.group(1)}[REDACTED]", value)
    redacted = _BEARER.sub("Bearer [REDACTED]", redacted)
    redacted = _JWT.sub("[REDACTED_TOKEN]", redacted)
    redacted = _PRIVATE_KEY.sub("[REDACTED_PRIVATE_KEY]", redacted)
    redacted = _GITHUB.sub("[REDACTED_TOKEN]", redacted)
    return _AWS_ACCESS_KEY.sub("[REDACTED_AWS_ACCESS_KEY]", redacted)
