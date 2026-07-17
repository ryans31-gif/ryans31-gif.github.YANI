"""Operational liveness and readiness endpoints."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from yani_backend.application.services import ReadinessService
from yani_backend.presentation.api.dependencies import get_readiness_service
from yani_backend.presentation.api.schemas.health import HealthResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthResponse, summary="Service health")
@router.get("/live", response_model=HealthResponse, summary="Service liveness")
async def liveness() -> HealthResponse:
    """Report that the API process is running."""
    return HealthResponse(service="api")


@router.get(
    "/ready",
    response_model=HealthResponse,
    summary="Service readiness",
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"description": "Dependency unavailable"}},
)
async def readiness(
    service: Annotated[ReadinessService, Depends(get_readiness_service)],
) -> HealthResponse:
    """Report whether required external dependencies can accept work."""
    try:
        await service.check()
    except Exception as exc:
        logger.warning("Readiness check failed", exc_info=exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service is not ready",
        ) from exc
    return HealthResponse(service="api")
