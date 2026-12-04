from __future__ import annotations

from fastapi import APIRouter, Request, Response, status

from app.core.config import settings
from app.core.deps import CurrentUser, SessionDep
from app.core.errors import UnauthorizedError
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    LogoutRequest,
    PublicUser,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenPair,
)
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE = "chefbro_refresh"


def _set_refresh_cookie(response: Response, tokens: TokenPair) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=tokens.refresh_token,
        max_age=settings.refresh_token_ttl_days * 24 * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/api/v1/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")


@router.post(
    "/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED
)
async def register(
    payload: RegisterRequest, request: Request, response: Response, session: SessionDep
) -> AuthResponse:
    user, tokens = await auth_service.register(
        session,
        email=payload.email,
        password=payload.password,
        display_name=payload.display_name,
        user_agent=request.headers.get("user-agent"),
    )
    _set_refresh_cookie(response, tokens)
    return AuthResponse(user=PublicUser.model_validate(user), tokens=tokens)


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest, request: Request, response: Response, session: SessionDep
) -> AuthResponse:
    user, tokens = await auth_service.login(
        session,
        email=payload.email,
        password=payload.password,
        user_agent=request.headers.get("user-agent"),
    )
    _set_refresh_cookie(response, tokens)
    return AuthResponse(user=PublicUser.model_validate(user), tokens=tokens)


@router.post("/refresh", response_model=TokenPair)
async def refresh(
    payload: RefreshRequest, request: Request, response: Response, session: SessionDep
) -> TokenPair:
    raw = payload.refresh_token or request.cookies.get(REFRESH_COOKIE)
    if not raw:
        raise UnauthorizedError("No refresh token supplied")
    tokens = await auth_service.refresh(
        session, refresh_token=raw, user_agent=request.headers.get("user-agent")
    )
    _set_refresh_cookie(response, tokens)
    return tokens


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def logout(
    payload: LogoutRequest, user: CurrentUser, response: Response, session: SessionDep
) -> None:
    await auth_service.logout(
        session, user=user, refresh_token=payload.refresh_token, all_devices=payload.all_devices
    )
    _clear_refresh_cookie(response)


@router.post("/forgot-password", response_model=ForgotPasswordResponse, status_code=202)
async def forgot_password(
    payload: ForgotPasswordRequest, session: SessionDep
) -> ForgotPasswordResponse:
    acknowledged, delivery = await auth_service.request_password_reset(session, payload.email)
    detail = (
        "If an account exists for that email, a reset link has been sent."
        if delivery
        else "If an account exists for that email, a reset link would be sent. Email delivery is "
        "not configured on this deployment."
    )
    return ForgotPasswordResponse(detail=detail, delivery_configured=delivery)


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def reset_password(payload: ResetPasswordRequest, session: SessionDep) -> None:
    await auth_service.reset_password(
        session, token=payload.token, new_password=payload.new_password
    )
