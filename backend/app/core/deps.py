"""Dependencies: authenticated user resolution and capability guards."""

from __future__ import annotations

import uuid
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.db import get_session
from app.core.errors import AIConfigurationError, TokenExpiredError, UnauthorizedError
from app.core.security import decode_access_token
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False, description="Access token from /auth/login")

SessionDep = Annotated[AsyncSession, Depends(get_session)]


async def _user_from_token(session: AsyncSession, token: str) -> User:
    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError as exc:
        raise TokenExpiredError() from exc
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid access token") from exc

    subject = payload.get("sub")
    if not subject:
        raise UnauthorizedError("Invalid access token")
    try:
        user_id = uuid.UUID(str(subject))
    except (ValueError, AttributeError) as exc:
        raise UnauthorizedError("Invalid access token") from exc

    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active or user.deleted_at is not None:
        raise UnauthorizedError("Account is not available")
    if int(payload.get("ver", 0)) != user.token_version:
        raise UnauthorizedError("Session has been revoked")
    return user


async def get_current_user(
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
) -> User:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Missing bearer token")
    return await _user_from_token(session, credentials.credentials)


async def get_optional_user(
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
) -> User | None:
    if credentials is None or not credentials.credentials:
        return None
    try:
        return await _user_from_token(session, credentials.credentials)
    except UnauthorizedError:
        return None


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def require_ai() -> None:
    if not settings.ai_enabled:
        raise AIConfigurationError(
            "The AI chef is not configured on this server. " + settings.settle_ai_missing_hint
        )


def client_meta(request: Request) -> dict:
    return {
        "ip": request.client.host if request.client else "unknown",
        "user_agent": (request.headers.get("user-agent") or "")[:255],
    }
