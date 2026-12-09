"""Local Ollama provider using its OpenAI-compatible HTTP surface."""

import httpx

from yani_backend.infrastructure.ai.providers.openai_compatible import OpenAICompatibleProvider


class OllamaProvider(OpenAICompatibleProvider):
    """Provider for a local Ollama server; no paid credential is required."""

    def __init__(
        self,
        *,
        base_url: str = "http://localhost:11434/v1",
        model: str,
        timeout_seconds: float,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(
            base_url=base_url,
            # Ollama ignores this compatibility header; keeping a non-secret value
            # avoids treating a local provider as an external credentialed provider.
            api_key="ollama-local",
            timeout_seconds=timeout_seconds,
            transport=transport,
        )
        if not model.strip():
            raise ValueError("AI_MODEL is required for Ollama")
        self.model = model.strip()

    @property
    def name(self) -> str:
        return "ollama"
