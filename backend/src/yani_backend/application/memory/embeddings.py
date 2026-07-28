"""Embedding provider ports and deterministic test implementation."""

from collections.abc import Sequence
from hashlib import sha256
from typing import Protocol

from yani_backend.application.memory.exceptions import VectorDimensionMismatchError


class EmbeddingProvider(Protocol):
    @property
    def model_name(self) -> str: ...

    @property
    def dimensions(self) -> int: ...

    async def embed_texts(self, texts: Sequence[str]) -> tuple[tuple[float, ...], ...]: ...

    async def embed_query(self, query: str) -> tuple[float, ...]: ...

    async def health_check(self) -> bool: ...


class MockEmbeddingProvider:
    """Stable hashed vectors; suitable for tests and offline development."""

    def __init__(self, *, model_name: str = "yani-mock-embedding-v1", dimensions: int = 64) -> None:
        if dimensions < 8:
            raise ValueError("embedding dimensions must be at least 8")
        self._model_name = model_name
        self._dimensions = dimensions

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dimensions(self) -> int:
        return self._dimensions

    def _embed(self, text: str) -> tuple[float, ...]:
        seed = sha256(text.encode("utf-8")).digest()
        values = []
        for index in range(self._dimensions):
            byte = seed[index % len(seed)]
            values.append((byte / 127.5) - 1.0)
        magnitude = sum(value * value for value in values) ** 0.5 or 1.0
        return tuple(value / magnitude for value in values)

    async def embed_texts(self, texts: Sequence[str]) -> tuple[tuple[float, ...], ...]:
        return tuple(self._embed(text) for text in texts)

    async def embed_query(self, query: str) -> tuple[float, ...]:
        return self._embed(query)

    async def health_check(self) -> bool:
        return True


class LocalEmbeddingProvider:
    """Adapter for a local model callable supplied by the host application."""

    def __init__(self, provider: EmbeddingProvider) -> None:
        self._provider = provider

    @property
    def model_name(self) -> str:
        return self._provider.model_name

    @property
    def dimensions(self) -> int:
        return self._provider.dimensions

    async def embed_texts(self, texts: Sequence[str]) -> tuple[tuple[float, ...], ...]:
        return await self._provider.embed_texts(texts)

    async def embed_query(self, query: str) -> tuple[float, ...]:
        return await self._provider.embed_query(query)

    async def health_check(self) -> bool:
        return await self._provider.health_check()


class OpenAICompatibleEmbeddingProvider:
    """HTTP adapter for OpenAI-compatible ``/embeddings`` endpoints."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model_name: str,
        dimensions: int,
        timeout_seconds: float,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._model_name = model_name
        self._dimensions = dimensions
        self._timeout_seconds = timeout_seconds

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dimensions(self) -> int:
        return self._dimensions

    async def _request(self, inputs: Sequence[str]) -> tuple[tuple[float, ...], ...]:
        import httpx

        async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
            response = await client.post(
                f"{self._base_url}/embeddings",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={"model": self._model_name, "input": list(inputs)},
            )
            response.raise_for_status()
            data = response.json().get("data", [])
        vectors = tuple(tuple(float(value) for value in item["embedding"]) for item in data)
        if any(len(vector) != self._dimensions for vector in vectors):
            raise VectorDimensionMismatchError(
                "Embedding provider returned incompatible dimensions"
            )
        return vectors

    async def embed_texts(self, texts: Sequence[str]) -> tuple[tuple[float, ...], ...]:
        return await self._request(texts)

    async def embed_query(self, query: str) -> tuple[float, ...]:
        vectors = await self._request((query,))
        return vectors[0]

    async def health_check(self) -> bool:
        try:
            await self.embed_query("health check")
        except Exception:
            return False
        return True
