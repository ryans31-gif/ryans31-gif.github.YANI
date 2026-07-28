"""Best-effort redaction for execution output and safe errors."""

import re


class SecretFilter:
    _patterns = (
        re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]{4,}"),
        re.compile(r"(?i)((?:api[_-]?key|token|password|secret)\s*[=:]\s*)[^\s,;]+"),
        re.compile(r"\b(?:sk|ghp|github_pat)_[A-Za-z0-9_-]{12,}\b"),
        re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
        re.compile(r"(?i)(postgres(?:ql)?://[^:/\s]+:)[^@\s]+@"),
    )

    def redact(self, value: str) -> str:
        redacted = value
        for pattern in self._patterns:
            if pattern.groups:
                redacted = pattern.sub(r"\1[REDACTED]", redacted)
            else:
                redacted = pattern.sub("[REDACTED]", redacted)
        return redacted
