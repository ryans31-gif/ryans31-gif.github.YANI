"""Provider-neutral response validation."""

from yani_backend.application.ai.exceptions import InvalidModelResponseError


class ResponseParser:
    """Normalize model text without interpreting hidden reasoning."""

    def parse(self, content: str) -> str:
        normalized = content.strip()
        if not normalized:
            raise InvalidModelResponseError()
        return normalized
