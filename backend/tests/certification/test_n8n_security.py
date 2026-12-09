"""Offline n8n authentication, idempotency, and secret-boundary contracts."""

import httpx
import pytest

from yani_backend.application.integrations import N8nClient, N8nWebhookError


@pytest.mark.asyncio
async def test_n8n_webhook_is_signed_and_project_scoped() -> None:
    captured: dict[str, object] = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        captured["headers"] = dict(request.headers)
        captured["body"] = request.content
        return httpx.Response(200, json={"accepted": True})

    client = N8nClient(
        base_url="http://n8n:5678",
        shared_secret="local-test-secret",
        transport=httpx.MockTransport(handler),
    )
    result = await client.trigger(
        project_id="project-a",
        workflow="engineering-hook",
        payload={"reference": "conversation-1", "event": "test"},
        idempotency_key="event-1",
    )
    headers = captured["headers"]
    assert result == {"accepted": True}
    assert isinstance(headers, dict)
    assert headers["x-yani-project"] == "project-a"
    assert headers["idempotency-key"] == "event-1"
    assert str(headers["x-yani-signature"]).startswith("sha256=")
    assert b"local-test-secret" not in captured["body"]  # type: ignore[operator]


@pytest.mark.asyncio
async def test_n8n_rejects_secret_payloads_and_auth_failures() -> None:
    client = N8nClient(
        base_url="http://n8n:5678",
        shared_secret="local-test-secret",
        transport=httpx.MockTransport(lambda _: httpx.Response(401)),
    )
    with pytest.raises(ValueError):
        await client.trigger(
            project_id="project-a",
            workflow="hook",
            payload={"api_key": "mock-secret"},
            idempotency_key="event-1",
        )
    with pytest.raises(N8nWebhookError, match="authentication failed"):
        await client.trigger(
            project_id="project-a",
            workflow="hook",
            payload={"reference": "safe"},
            idempotency_key="event-1",
        )
