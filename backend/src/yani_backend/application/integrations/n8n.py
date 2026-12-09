"""Safe n8n webhook client.

The backend sends references and bounded metadata only.  The shared secret is used
to sign requests and is never placed in payloads, logs, or exceptions.
"""

import hashlib
import hmac
import json
import time
from collections.abc import Mapping
from typing import Any

import httpx

from yani_backend.application.memory.secret_scanner import contains_secret


class N8nWebhookError(RuntimeError):
    """A safe, non-secret n8n integration failure."""


class N8nClient:
    """Authenticated, idempotent n8n webhook transport."""

    def __init__(
        self,
        *,
        base_url: str,
        shared_secret: str,
        timeout_seconds: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not base_url.startswith("http://") and not base_url.startswith("https://"):
            raise ValueError("n8n base URL must use HTTP(S)")
        if not shared_secret.strip():
            raise ValueError("n8n shared secret is required")
        self._base_url = base_url.rstrip("/")
        self._shared_secret = shared_secret
        self._timeout = httpx.Timeout(timeout_seconds)
        self._transport = transport

    @staticmethod
    def _canonical_payload(payload: Mapping[str, Any]) -> bytes:
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
        if contains_secret(encoded):
            raise ValueError("n8n payload contains secret-like content")
        return encoded.encode("utf-8")

    def signature(self, *, timestamp: str, body: bytes) -> str:
        digest = hmac.new(
            self._shared_secret.encode("utf-8"),
            f"{timestamp}.".encode("ascii") + body,
            hashlib.sha256,
        ).hexdigest()
        return f"sha256={digest}"

    async def trigger(
        self,
        *,
        project_id: str,
        workflow: str,
        payload: Mapping[str, Any],
        idempotency_key: str,
    ) -> dict[str, Any]:
        if not project_id or not workflow or not idempotency_key:
            raise ValueError("project_id, workflow, and idempotency_key are required")
        if "/" in workflow or "\\" in workflow or workflow in {".", ".."}:
            raise ValueError("workflow must be a simple n8n webhook name")
        body = self._canonical_payload(payload)
        timestamp = str(int(time.time()))
        headers = {
            "Content-Type": "application/json",
            "X-Yani-Project": project_id,
            "X-Yani-Timestamp": timestamp,
            "X-Yani-Signature": self.signature(timestamp=timestamp, body=body),
            "Idempotency-Key": idempotency_key,
        }
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout, transport=self._transport
            ) as client:
                response = await client.post(
                    f"{self._base_url}/webhook/{workflow}", content=body, headers=headers
                )
        except httpx.TimeoutException as exc:
            raise N8nWebhookError("n8n webhook timed out") from exc
        except httpx.HTTPError as exc:
            raise N8nWebhookError("n8n webhook unavailable") from exc
        if response.status_code in {401, 403}:
            raise N8nWebhookError("n8n webhook authentication failed")
        if response.is_error:
            raise N8nWebhookError(f"n8n webhook returned HTTP {response.status_code}")
        try:
            result = response.json()
        except ValueError as exc:
            raise N8nWebhookError("n8n webhook returned invalid JSON") from exc
        if not isinstance(result, dict):
            raise N8nWebhookError("n8n webhook response must be an object")
        return result
