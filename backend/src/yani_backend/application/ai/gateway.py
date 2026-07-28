"""Single provider-independent gateway for all model requests."""

from collections.abc import AsyncIterator, Mapping

from yani_backend.application.ai.exceptions import MissingProviderConfigurationError
from yani_backend.application.ai.providers import (
    AIProvider,
    AIResponse,
    AIStreamChunk,
    GenerationRequest,
    ProviderMessage,
)


class ModelGateway:
    """Select one configured provider and enforce common generation settings."""

    def __init__(
        self,
        *,
        providers: Mapping[str, AIProvider],
        provider_name: str,
        model: str,
        max_output_tokens: int,
        temperature: float,
    ) -> None:
        try:
            provider = providers[provider_name]
        except KeyError as exc:
            raise MissingProviderConfigurationError(
                f"AI provider '{provider_name}' is not registered"
            ) from exc
        if not model.strip():
            raise MissingProviderConfigurationError("AI_MODEL must be configured")
        self._provider = provider
        self._model = model.strip()
        self._max_output_tokens = max_output_tokens
        self._temperature = temperature

    @property
    def provider_name(self) -> str:
        return self._provider.name

    @property
    def model(self) -> str:
        return self._model

    @property
    def supports_streaming(self) -> bool:
        return self._provider.supports_streaming

    def _request(self, messages: tuple[ProviderMessage, ...]) -> GenerationRequest:
        return GenerationRequest(
            messages=messages,
            model=self._model,
            max_output_tokens=self._max_output_tokens,
            temperature=self._temperature,
        )

    async def generate(self, messages: tuple[ProviderMessage, ...]) -> AIResponse:
        """Generate through the selected provider."""
        return await self._provider.generate(self._request(messages))

    async def generate_for_model(
        self, messages: tuple[ProviderMessage, ...], model: str
    ) -> AIResponse:
        """Generate with a registry-selected model through the same provider boundary."""
        selected = model.strip()
        if not selected:
            raise MissingProviderConfigurationError("agent model must not be empty")
        request = GenerationRequest(
            messages=messages,
            model=selected,
            max_output_tokens=self._max_output_tokens,
            temperature=self._temperature,
        )
        return await self._provider.generate(request)

    async def stream(
        self,
        messages: tuple[ProviderMessage, ...],
    ) -> AsyncIterator[AIStreamChunk]:
        """Stream when supported, otherwise yield one complete fallback chunk."""
        request = self._request(messages)
        if self._provider.supports_streaming:
            async for chunk in self._provider.stream(request):
                yield chunk
            return

        response = await self._provider.generate(request)
        yield AIStreamChunk(
            content=response.content,
            provider=response.provider,
            model=response.model,
            usage=response.usage,
            finish_reason=response.finish_reason,
        )

    async def health_check(self) -> bool:
        return await self._provider.health_check()

    async def list_models(self) -> tuple[str, ...]:
        return await self._provider.list_models()
