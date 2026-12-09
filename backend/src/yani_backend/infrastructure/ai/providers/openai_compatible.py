"""Async HTTP adapter for OpenAI-compatible chat completion APIs."""

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from yani_backend.application.ai.exceptions import (
    InvalidModelResponseError,
    ProviderAuthenticationError,
    ProviderRequestError,
    ProviderTimeoutError,
    StreamingFailureError,
)
from yani_backend.application.ai.providers import (
    AIProvider,
    AIResponse,
    AIStreamChunk,
    GenerationRequest,
    TokenUsage,
)


class OpenAICompatibleProvider(AIProvider):
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        timeout_seconds: float,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not base_url.strip() or not api_key.strip():
            raise ValueError("base_url and api_key are required")
        self._base_url = base_url.rstrip("/")
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._timeout = httpx.Timeout(timeout_seconds)
        self._transport = transport

    @property
    def name(self) -> str:
        return "openai_compatible"

    @property
    def supports_streaming(self) -> bool:
        return True

    @staticmethod
    def _payload(request: GenerationRequest, *, stream: bool) -> dict[str, Any]:
        return {
            "model": request.model,
            "messages": [
                {"role": message.role.value, "content": message.content}
                for message in request.messages
            ],
            "max_tokens": request.max_output_tokens,
            "temperature": request.temperature,
            "stream": stream,
        }

    @staticmethod
    def _raise_for_status(response: httpx.Response) -> None:
        if response.status_code in {401, 403}:
            raise ProviderAuthenticationError
        if response.is_error:
            raise ProviderRequestError(f"AI provider returned HTTP {response.status_code}")

    async def generate(self, request: GenerationRequest) -> AIResponse:
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = await client.post(
                    f"{self._base_url}/chat/completions",
                    headers=self._headers,
                    json=self._payload(request, stream=False),
                )
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError from exc
        except httpx.HTTPError as exc:
            raise ProviderRequestError from exc
        self._raise_for_status(response)
        try:
            body = response.json()
            choice = body["choices"][0]
            content = choice["message"]["content"]
            usage_body = body.get("usage", {})
            if not isinstance(content, str) or not content.strip():
                raise InvalidModelResponseError
            return AIResponse(
                content=content,
                provider=self.name,
                model=str(body.get("model") or request.model),
                usage=TokenUsage(
                    input_tokens=usage_body.get("prompt_tokens"),
                    output_tokens=usage_body.get("completion_tokens"),
                ),
                finish_reason=choice.get("finish_reason"),
            )
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise InvalidModelResponseError from exc

    async def stream(self, request: GenerationRequest) -> AsyncIterator[AIStreamChunk]:
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                async with client.stream(
                    "POST",
                    f"{self._base_url}/chat/completions",
                    headers=self._headers,
                    json=self._payload(request, stream=True),
                ) as response:
                    self._raise_for_status(response)
                    async for line in response.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if not data or data == "[DONE]":
                            continue
                        yield self._parse_stream_chunk(data, request.model)
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError from exc
        except httpx.HTTPError as exc:
            raise StreamingFailureError from exc

    def _parse_stream_chunk(self, data: str, fallback_model: str) -> AIStreamChunk:
        try:
            body = json.loads(data)
            choice = body["choices"][0]
            delta = choice.get("delta", {})
            content = delta.get("content") or ""
            usage_body = body.get("usage")
            usage = None
            if usage_body:
                usage = TokenUsage(
                    input_tokens=usage_body.get("prompt_tokens"),
                    output_tokens=usage_body.get("completion_tokens"),
                )
            return AIStreamChunk(
                content=content,
                provider=self.name,
                model=str(body.get("model") or fallback_model),
                usage=usage,
                finish_reason=choice.get("finish_reason"),
            )
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
            raise StreamingFailureError from exc

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = await client.get(f"{self._base_url}/models", headers=self._headers)
            return response.is_success
        except httpx.HTTPError:
            return False

    async def list_models(self) -> tuple[str, ...]:
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = await client.get(f"{self._base_url}/models", headers=self._headers)
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError from exc
        except httpx.HTTPError as exc:
            raise ProviderRequestError from exc
        self._raise_for_status(response)
        try:
            body = response.json()
            models = body["data"]
            # Ollama returns a null data field when no local model has been
            # pulled yet. Treat that as an empty catalog rather than making
            # health/model discovery fail for an otherwise healthy provider.
            if models is None:
                return ()
            return tuple(str(model["id"]) for model in models)
        except (KeyError, TypeError, ValueError) as exc:
            raise InvalidModelResponseError from exc
