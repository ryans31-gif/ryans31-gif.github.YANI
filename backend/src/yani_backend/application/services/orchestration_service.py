"""Thin service facade kept separate from HTTP controllers."""

from yani_backend.application.orchestration.manager import OrchestrationManager


class OrchestrationService(OrchestrationManager):
    """Compatibility facade for dependency injection and future policy adapters."""
