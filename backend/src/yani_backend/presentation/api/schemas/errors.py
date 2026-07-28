"""RFC 9457-inspired HTTP error contracts."""

from pydantic import BaseModel, ConfigDict, Field


class ValidationIssue(BaseModel):
    """One invalid request field reported as a Problem Details extension."""

    model_config = ConfigDict(extra="forbid")

    location: list[str | int]
    message: str
    code: str


class ProblemDetail(BaseModel):
    """Stable machine-readable error response."""

    model_config = ConfigDict(extra="forbid")

    type: str = Field(description="URI reference identifying the problem category")
    title: str
    status: int = Field(ge=400, le=599)
    detail: str
    instance: str = Field(description="Request path for this occurrence")
    code: str = Field(description="Stable application error code")
    request_id: str = Field(description="Correlation identifier for this occurrence")
    errors: list[ValidationIssue] | None = None
