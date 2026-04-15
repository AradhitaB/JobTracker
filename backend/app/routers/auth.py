from __future__ import annotations

from fastapi import APIRouter, Response

from app.dependencies import CurrentUser, DBSession
from app.schemas.auth import LoginRequest, MeResponse, TokenResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, response: Response, db: DBSession) -> TokenResponse:
    access_token, refresh_token = await auth_service.login(body.email, body.password, db)
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=60 * 60 * 24 * 7,  # 7 days
        path="/api/auth/refresh",
    )
    return TokenResponse(access_token=access_token)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(response: Response, refresh_token: str | None = None) -> TokenResponse:
    """Exchange a refresh token (from HttpOnly cookie) for a new access token."""
    from fastapi import Cookie, Request
    # The cookie is named "refresh_token"; handled via dependency below but
    # for simplicity we read it from the cookie directly in the route.
    # This endpoint is called by the frontend axios interceptor automatically.
    from app.core.security import create_access_token, decode_token

    if refresh_token is None:
        from app.core.exceptions import CredentialsError
        raise CredentialsError("No refresh token provided")

    subject = decode_token(refresh_token, expected_type="refresh")
    new_access = create_access_token(subject)
    new_refresh = create_access_token(subject)  # rotate refresh
    response.set_cookie(
        key="refresh_token",
        value=new_refresh,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=60 * 60 * 24 * 7,
        path="/api/auth/refresh",
    )
    return TokenResponse(access_token=new_access)


@router.post("/logout")
async def logout(response: Response) -> dict:
    response.delete_cookie("refresh_token", path="/api/auth/refresh")
    return {"detail": "Logged out"}


@router.get("/me", response_model=MeResponse)
async def me(current_user: CurrentUser) -> MeResponse:
    return MeResponse(email=current_user)
