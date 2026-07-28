"""Authentication API contracts reserved for the authentication milestone."""

from http import HTTPStatus
from typing import Annotated, Any, Never

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm

from yani_backend.application.errors import FeatureUnavailableError
from yani_backend.application.security import AuthPrincipal
from yani_backend.application.services import IdentityService
from yani_backend.presentation.api.dependencies import get_current_principal, get_identity_service
from yani_backend.presentation.api.errors import problem_response
from yani_backend.presentation.api.schemas.auth import (
    RefreshTokenRequest,
    RegistrationRequest,
    SessionResponse,
    TokenResponse,
)

router = APIRouter(prefix="/auth", tags=["auth"])
_unavailable: dict[int | str, dict[str, Any]] = {
    HTTPStatus.NOT_IMPLEMENTED: problem_response(
        HTTPStatus.NOT_IMPLEMENTED,
        "Authentication orchestration is reserved for a later milestone",
    )
}


@router.post(
    "/token",
    response_model=TokenResponse,
    responses=_unavailable,
    summary="Create an access token",
)
async def issue_token(
    credentials: Annotated[OAuth2PasswordRequestForm, Depends()],
    identities: Annotated[IdentityService, Depends(get_identity_service)],
) -> TokenResponse:
    """Authenticate an email/password pair and issue the established JWT."""
    session = await identities.authenticate(
        email=credentials.username,
        password=credentials.password,
    )
    return TokenResponse(
        access_token=session.access_token,
        expires_in=session.expires_in,
    )


@router.post("/register", response_model=TokenResponse, status_code=HTTPStatus.CREATED)
async def register(
    request: RegistrationRequest,
    identities: Annotated[IdentityService, Depends(get_identity_service)],
) -> TokenResponse:
    """Register a local development account and issue a JWT session."""
    session = await identities.register(
        email=request.email,
        display_name=request.display_name,
        password=request.password,
    )
    return TokenResponse(
        access_token=session.access_token,
        expires_in=session.expires_in,
    )


@router.post(
    "/token/refresh",
    response_model=TokenResponse,
    responses=_unavailable,
    summary="Refresh an access token",
)
async def refresh_token(token: RefreshTokenRequest) -> Never:
    """Reserve the refresh contract without implementing session rotation."""
    del token
    raise FeatureUnavailableError("auth.refresh_token")


@router.get(
    "/session",
    response_model=SessionResponse,
    summary="Get the current session",
)
async def get_session(
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
) -> SessionResponse:
    """Return identity and grants from a validated bearer token."""
    return SessionResponse(
        subject=principal.subject,
        roles=sorted(principal.roles),
        permissions=sorted(principal.permissions),
    )


@router.delete(
    "/session",
    response_model=None,
    status_code=HTTPStatus.NO_CONTENT,
    summary="End the current session",
)
async def end_session(
    _: Annotated[AuthPrincipal, Depends(get_current_principal)],
) -> None:
    """Acknowledge logout; stateless JWT removal is handled by the client."""
