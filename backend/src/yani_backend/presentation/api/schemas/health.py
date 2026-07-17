"""Health endpoint response schemas."""

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Stable operational response shape."""

    status: Literal["ok"] = "ok"
    service: str
