"""Outbound integrations with explicit authentication and project scoping."""

from yani_backend.application.integrations.n8n import N8nClient, N8nWebhookError

__all__ = ["N8nClient", "N8nWebhookError"]
