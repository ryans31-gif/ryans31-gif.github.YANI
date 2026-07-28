"""Provider-neutral model request and response contracts."""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass

from yani_backend.domain.value_objects import MessageRole


@dataclass(frozen=True, slots=True)
class ProviderMessage:
    role: MessageRole
    content: str

    def __post_init__(self) -> None:
        if not self.content.strip():
            raise ValueError("provider message content must not be empty")


@dataclass(frozen=True, slots=True)
class GenerationRequest:
    messages: tuple[ProviderMessage, ...]
    model: str
    max_output_tokens: int
    temperature: float

    def __post_init__(self) -> None:
        if not self.messages:
            raise ValueError("generation request requires at least one message")
        if not self.model.strip():
            raise ValueError("model must not be empty")


@dataclass(frozen=True, slots=True)
class TokenUsage:
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class AIResponse:
    content: str
    provider: str
    model: str
    usage: TokenUsage = TokenUsage()
    finish_reason: str | None = None


@dataclass(frozen=True, slots=True)
class AIStreamChunk:
    content: str
    provider: str
    model: str
    usage: TokenUsage | None = None
    finish_reason: str | None = None


class AIProvider(ABC):
    """Abstract interface implemented by every model provider adapter."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the stable provider identifier."""

    @property
    @abstractmethod
    def supports_streaming(self) -> bool:
        """Return whether the adapter can stream incremental text."""

    @abstractmethod
    async def generate(self, request: GenerationRequest) -> AIResponse:
        """Generate one complete response."""

    @abstractmethod
    def stream(self, request: GenerationRequest) -> AsyncIterator[AIStreamChunk]:
        """Yield incremental response chunks."""

    @abstractmethod
    async def health_check(self) -> bool:
        """Return whether the provider is currently reachable."""

    @abstractmethod
    async def list_models(self) -> tuple[str, ...]:
        """Return model identifiers visible to the configured credentials."""
