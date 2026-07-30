"""Translate framework and application failures to Problem Details responses."""

import logging
from collections.abc import Mapping
from http import HTTPStatus
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from yani_backend.application.ai.exceptions import (
    AIError,
    ContextLengthExceededError,
    ConversationNotFoundError,
    MissingProviderConfigurationError,
    ProviderAuthenticationError,
    ProviderTimeoutError,
    UnauthorizedConversationAccessError,
)
from yani_backend.application.context import get_request_id
from yani_backend.application.errors import (
    ApplicationError,
    AuthenticationError,
    FeatureUnavailableError,
    ResourceConflictError,
    ResourceNotFoundError,
)
from yani_backend.application.execution.exceptions import (
    ApprovalRequiredError,
    ExecutionConflictError,
    ExecutionDeniedError,
    ExecutionNotFoundError,
    RunnerUnavailableError,
)
from yani_backend.application.memory.exceptions import (
    MemoryPolicyError,
    SecretContentRejectedError,
    UnauthorizedMemoryAccessError,
    VectorStoreUnavailableError,
)
from yani_backend.application.operations.exceptions import (
    BackupVerificationError,
    DeploymentApprovalRequiredError,
    DeploymentHealthError,
    DeploymentNotFoundError,
    ProductionAccessDeniedError,
)
from yani_backend.application.plugins.exceptions import (
    PluginConflictError,
    PluginPermissionError,
    PluginStateError,
    PluginVerificationError,
)
from yani_backend.presentation.api.middleware import REQUEST_ID_HEADER
from yani_backend.presentation.api.schemas.errors import ProblemDetail, ValidationIssue

logger = logging.getLogger(__name__)

PROBLEM_CONTENT_TYPE = "application/problem+json"


def problem_response(status_code: int, description: str) -> dict[str, Any]:
    """Build an OpenAPI response declaration for a Problem Details response."""
    return {
        "description": description,
        "model": ProblemDetail,
        "content": {PROBLEM_CONTENT_TYPE: {}},
    }


def _request_id(request: Request) -> str:
    request_id = getattr(request.state, "request_id", None) or get_request_id()
    if isinstance(request_id, str):
        return request_id
    return str(uuid4())


def _title(status_code: int) -> str:
    try:
        return HTTPStatus(status_code).phrase
    except ValueError:
        return "Request failed"


def _response(
    request: Request,
    *,
    status_code: int,
    code: str,
    detail: str,
    headers: Mapping[str, str] | None = None,
    errors: list[ValidationIssue] | None = None,
) -> JSONResponse:
    request_id = _request_id(request)
    response_headers = dict(headers or {})
    response_headers.setdefault(REQUEST_ID_HEADER, request_id)
    problem = ProblemDetail(
        type=f"urn:yani:error:{code}",
        title=_title(status_code),
        status=status_code,
        detail=detail,
        instance=request.url.path,
        code=code,
        request_id=request_id,
        errors=errors,
    )
    return JSONResponse(
        status_code=status_code,
        content=problem.model_dump(exclude_none=True),
        headers=response_headers,
        media_type=PROBLEM_CONTENT_TYPE,
    )


async def application_error_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Translate expected application failures without leaking implementation details."""
    if not isinstance(exc, ApplicationError):
        raise TypeError("Application error handler received an unsupported exception")
    headers: dict[str, str] | None = None
    if isinstance(exc, MissingProviderConfigurationError):
        status_code = HTTPStatus.SERVICE_UNAVAILABLE
    elif isinstance(exc, ProviderTimeoutError):
        status_code = HTTPStatus.GATEWAY_TIMEOUT
    elif isinstance(exc, ContextLengthExceededError):
        status_code = HTTPStatus.REQUEST_ENTITY_TOO_LARGE
    elif isinstance(exc, (ProviderAuthenticationError, AIError)):
        status_code = HTTPStatus.BAD_GATEWAY
    elif isinstance(exc, ConversationNotFoundError):
        status_code = HTTPStatus.NOT_FOUND
    elif isinstance(exc, UnauthorizedConversationAccessError):
        status_code = HTTPStatus.FORBIDDEN
    elif isinstance(exc, ExecutionNotFoundError):
        status_code = HTTPStatus.NOT_FOUND
    elif isinstance(exc, ExecutionDeniedError):
        status_code = HTTPStatus.FORBIDDEN
    elif isinstance(exc, (ExecutionConflictError, ApprovalRequiredError)):
        status_code = HTTPStatus.CONFLICT
    elif isinstance(exc, RunnerUnavailableError):
        status_code = HTTPStatus.SERVICE_UNAVAILABLE
    elif isinstance(exc, UnauthorizedMemoryAccessError):
        status_code = HTTPStatus.FORBIDDEN
    elif isinstance(exc, VectorStoreUnavailableError):
        status_code = HTTPStatus.SERVICE_UNAVAILABLE
    elif isinstance(exc, (MemoryPolicyError, SecretContentRejectedError)):
        status_code = HTTPStatus.UNPROCESSABLE_ENTITY
    elif isinstance(exc, (PluginPermissionError, PluginVerificationError)):
        status_code = HTTPStatus.UNPROCESSABLE_ENTITY
    elif isinstance(exc, (PluginConflictError, PluginStateError)):
        status_code = HTTPStatus.CONFLICT
    elif isinstance(exc, (ProductionAccessDeniedError,)):
        status_code = HTTPStatus.FORBIDDEN
    elif isinstance(exc, DeploymentNotFoundError):
        status_code = HTTPStatus.NOT_FOUND
    elif isinstance(
        exc,
        (DeploymentApprovalRequiredError, BackupVerificationError, DeploymentHealthError),
    ):
        status_code = HTTPStatus.CONFLICT
    elif isinstance(exc, FeatureUnavailableError):
        status_code = HTTPStatus.NOT_IMPLEMENTED
    elif isinstance(exc, AuthenticationError):
        status_code = HTTPStatus.UNAUTHORIZED
        headers = {"WWW-Authenticate": "Bearer"}
    elif isinstance(exc, ResourceNotFoundError):
        status_code = HTTPStatus.NOT_FOUND
    elif isinstance(exc, ResourceConflictError):
        status_code = HTTPStatus.CONFLICT
    else:
        status_code = HTTPStatus.BAD_REQUEST
    return _response(
        request,
        status_code=status_code,
        code=exc.code,
        detail=exc.detail,
        headers=headers,
    )


async def validation_error_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Translate request validation failures to a stable extension shape."""
    if not isinstance(exc, RequestValidationError):
        raise TypeError("Validation error handler received an unsupported exception")
    issues = [
        ValidationIssue(
            location=list(error["loc"]),
            message=error["msg"],
            code=error["type"],
        )
        for error in exc.errors()
    ]
    return _response(
        request,
        status_code=HTTPStatus.UNPROCESSABLE_ENTITY,
        code="request_validation_failed",
        detail="The request did not satisfy the API contract",
        errors=issues,
    )


async def http_error_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Normalize framework HTTP errors, including routing failures."""
    if not isinstance(exc, StarletteHTTPException):
        raise TypeError("HTTP error handler received an unsupported exception")
    detail = exc.detail if isinstance(exc.detail, str) else _title(exc.status_code)
    return _response(
        request,
        status_code=exc.status_code,
        code=f"http_{exc.status_code}",
        detail=detail,
        headers=exc.headers,
    )


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Log unexpected failures and return a non-sensitive response."""
    logger.exception(
        "Unhandled request error",
        exc_info=exc,
        extra={"request_id": _request_id(request)},
    )
    return _response(
        request,
        status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
        code="internal_server_error",
        detail="An unexpected error occurred",
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Install the standardized exception translation policy on ``app``."""
    app.add_exception_handler(ApplicationError, application_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)
