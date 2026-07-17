"""HTTP dependency wiring."""

from typing import cast

from fastapi import Request

from yani_backend.application.services import ReadinessService


def get_readiness_service(request: Request) -> ReadinessService:
    """Resolve the pre-wired readiness service for a request."""
    return cast(ReadinessService, request.app.state.readiness_service)
