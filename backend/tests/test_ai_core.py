"""Unit contracts for provider-independent AI behavior."""

import base64
import json

import httpx
import pytest

from yani_backend.application.ai.exceptions import (
    MissingProviderConfigurationError,
    ProviderAuthenticationError,
    ProviderRequestError,
    ProviderTimeoutError,
)
from yani_backend.application.ai.gateway import ModelGateway
from yani_backend.application.ai.prompt_builder import ProjectContext, PromptBuilder
from yani_backend.application.ai.providers import AIStreamChunk, GenerationRequest, ProviderMessage
from yani_backend.application.orchestrator import (
    ENGINEERING_SYSTEM_PROMPT,
    Intent,
    IntentClassifier,
)
from yani_backend.domain.value_objects import MessageRole
from yani_backend.infrastructure.ai import MockProvider, OpenAICompatibleProvider
from yani_backend.presentation.api.routers.chat import format_sse


def request_for(content: str = "Explain a database index") -> GenerationRequest:
    return GenerationRequest(
        messages=(ProviderMessage(role=MessageRole.USER, content=content),),
        model="test-model",
        max_output_tokens=128,
        temperature=0.1,
    )


async def test_mock_provider_is_deterministic_and_streams() -> None:
    provider = MockProvider()

    first = await provider.generate(request_for())
    second = await provider.generate(request_for())
    chunks = [chunk async for chunk in provider.stream(request_for())]

    assert first == second
    assert first.provider == "mock"
    assert "Explain a database index" in first.content
    assert "".join(chunk.content for chunk in chunks) == first.content
    assert chunks[-1].usage == first.usage
    assert await provider.health_check() is True
    assert await provider.list_models() == ("mock-engineer-v1",)


async def test_mock_provider_returns_structured_extension_proposal() -> None:
    payload = base64.b64encode(
        json.dumps(
            {
                "task": "Document this function",
                "path": "src/example.py",
                "language": "python",
                "selected": "def example():\n    pass",
                "range": {
                    "start": {"line": 0, "character": 0},
                    "end": {"line": 1, "character": 8},
                },
            }
        ).encode()
    ).decode()
    marker = (
        '<yani_extension_proposal_request encoding="base64">'
        f"{payload}</yani_extension_proposal_request>"
    )

    response = await MockProvider().generate(request_for(marker))
    proposal = json.loads(response.content)

    assert proposal["status"] == "proposed"
    assert proposal["files"] == ["src/example.py"]
    assert proposal["operations"][0]["kind"] == "update"
    assert proposal["operations"][0]["expectedContent"] == "def example():\n    pass"
    assert proposal["operations"][0]["range"]["end"]["line"] == 1


async def test_gateway_selects_only_registered_provider() -> None:
    provider = MockProvider()
    gateway = ModelGateway(
        providers={"mock": provider},
        provider_name="mock",
        model="mock-engineer-v1",
        max_output_tokens=64,
        temperature=0,
    )

    response = await gateway.generate(request_for().messages)

    assert gateway.provider_name == "mock"
    assert response.model == "mock-engineer-v1"
    with pytest.raises(MissingProviderConfigurationError):
        ModelGateway(
            providers={"mock": provider},
            provider_name="missing",
            model="model",
            max_output_tokens=64,
            temperature=0,
        )


def test_prompt_builder_includes_allowlisted_context_and_filters_secrets() -> None:
    builder = PromptBuilder(system_prompt=ENGINEERING_SYSTEM_PROMPT, context_char_limit=10_000)
    project = ProjectContext(
        name="Payments",
        description="DATABASE_URL=postgresql://admin:hunter2@db/prod",
        requirements="Authorization: Bearer abc.def-123",
        decisions="api_key='live-secret' and password: super-secret",
        technology_stack=("Python", "PostgreSQL"),
    )

    prompt = builder.build(
        project=project,
        history=(
            ProviderMessage(
                role=MessageRole.USER,
                content=(
                    "Help me design a table; access_token=history-secret "
                    "$argon2id$v=19$m=65536,t=3,p=4$hash"
                ),
            ),
        ),
        intent="database",
        learning_mode=True,
    )
    serialized = "\n".join(message.content for message in prompt)

    assert "Payments" in serialized
    assert "Python, PostgreSQL" in serialized
    assert "Detected intent: database" in serialized
    assert "[REDACTED]" in serialized
    assert "hunter2" not in serialized
    assert "live-secret" not in serialized
    assert "super-secret" not in serialized
    assert "abc.def-123" not in serialized
    assert "history-secret" not in serialized
    assert "$argon2id$" not in serialized


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Why does this function work?", Intent.EXPLANATION),
        ("Debug this traceback", Intent.DEBUGGING),
        ("Implement a parser", Intent.CODE_GENERATION),
        ("Plan the next milestone", Intent.PROJECT_PLANNING),
        ("Review this clean architecture", Intent.ARCHITECTURE),
        ("Explain TCP subnet routing", Intent.NETWORKING),
        ("Optimize this PostgreSQL query", Intent.DATABASE),
        ("How do neural embeddings work?", Intent.MACHINE_LEARNING),
        ("Write pytest coverage", Intent.TESTING),
        ("Update the README", Intent.DOCUMENTATION),
        ("How do I rename a folder?", Intent.GENERAL_COMPUTING),
    ],
)
def test_intent_classifier(text: str, expected: Intent) -> None:
    assert IntentClassifier().classify(text) is expected


async def test_openai_compatible_provider_maps_timeout() -> None:
    async def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow provider", request=request)

    provider = OpenAICompatibleProvider(
        base_url="https://provider.invalid/v1",
        api_key="test-key",
        timeout_seconds=1,
        transport=httpx.MockTransport(timeout),
    )

    with pytest.raises(ProviderTimeoutError):
        await provider.generate(request_for())


@pytest.mark.parametrize(
    ("status_code", "error_type"),
    [(401, ProviderAuthenticationError), (500, ProviderRequestError)],
)
async def test_openai_compatible_provider_maps_http_errors(
    status_code: int,
    error_type: type[Exception],
) -> None:
    async def response(_: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json={"error": "sensitive provider detail"})

    provider = OpenAICompatibleProvider(
        base_url="https://provider.invalid/v1",
        api_key="test-key",
        timeout_seconds=1,
        transport=httpx.MockTransport(response),
    )

    with pytest.raises(error_type):
        await provider.generate(request_for())


async def test_openai_compatible_stream_parses_sse() -> None:
    async def response(_: httpx.Request) -> httpx.Response:
        body = (
            'data: {"model":"served-model","choices":[{"delta":{"content":"Hi"},'
            '"finish_reason":null}]}\n\n'
            'data: {"model":"served-model","choices":[{"delta":{},'
            '"finish_reason":"stop"}],"usage":{"prompt_tokens":2,'
            '"completion_tokens":1}}\n\ndata: [DONE]\n\n'
        )
        return httpx.Response(200, text=body)

    provider = OpenAICompatibleProvider(
        base_url="https://provider.invalid/v1",
        api_key="test-key",
        timeout_seconds=1,
        transport=httpx.MockTransport(response),
    )

    chunks: list[AIStreamChunk] = [chunk async for chunk in provider.stream(request_for())]

    assert "".join(chunk.content for chunk in chunks) == "Hi"
    assert chunks[-1].finish_reason == "stop"
    assert chunks[-1].usage is not None
    assert chunks[-1].usage.output_tokens == 1


def test_sse_formatter_emits_one_json_event() -> None:
    event = format_sse("token", {"delta": "hello\nworld"})

    assert event.startswith("event: token\ndata: ")
    assert event.endswith("\n\n")
    assert "hello\\nworld" in event
    assert event.count("data:") == 1
