"""Authentication service.

Refresh tokens are opaque, stored hashed, rotated on every use, and grouped into a family so
reuse of a rotated token revokes the whole family (theft signal). Access tokens carry
`token_version`, which is bumped on password reset / "log out everywhere" to invalidate them
immediately.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import (
    ConflictError,
    InvalidCredentialsError,
    UnauthorizedError,
    ValidationAppError,
)
from app.core.security import (
    PasswordTooLongError,
    create_access_token,
    hash_password,
    new_opaque_token,
    token_fingerprint,
    verify_password,
)
from app.models.user import User
from app.repositories import users as users_repo
from app.schemas.auth import TokenPair
from app.services import email as email_service


def _as_utc(value: datetime) -> datetime:
    """SQLite returns naive datetimes; treat anything naive as UTC."""
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _token_pair(user: User, refresh_raw: str) -> TokenPair:
    access, expires_in = create_access_token(str(user.id), user.token_version)
    return TokenPair(
        access_token=access,
        expires_in=expires_in,
        refresh_token=refresh_raw,
        token_type="bearer",
    )


async def _new_session(
    session: AsyncSession, user: User, user_agent: str | None
) -> TokenPair:
    raw = new_opaque_token()
    await users_repo.add_refresh_token(
        session,
        user_id=user.id,
        token_hash=token_fingerprint(raw),
        family_id=uuid.uuid4(),
        expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_ttl_days),
        user_agent=(user_agent or "")[:255] or None,
    )
    return _token_pair(user, raw)


async def register(
    session: AsyncSession,
    *,
    email: str,
    password: str,
    display_name: str | None,
    user_agent: str | None = None,
) -> tuple[User, TokenPair]:
    if await users_repo.by_email(session, email):
        raise ConflictError("An account with this email already exists")
    try:
        password_hash = hash_password(password)
    except PasswordTooLongError as exc:
        raise ValidationAppError(str(exc)) from exc

    name = (display_name or email.split("@")[0]).strip()[:80] or "Chef"
    user = await users_repo.create_user(
        session, email=email, password_hash=password_hash, display_name=name
    )
    tokens = await _new_session(session, user, user_agent)
    await session.commit()
    await session.refresh(user)
    return user, tokens


async def login(
    session: AsyncSession,
    *,
    email: str,
    password: str,
    user_agent: str | None = None,
) -> tuple[User, TokenPair]:
    user = await users_repo.by_email(session, email)
    # Always run a verification to keep timing similar for unknown accounts.
    stored_hash = user.password_hash if user else "$2b$12$" + "x" * 53
    valid = verify_password(password, stored_hash)
    if not user or not valid or not user.is_active or user.deleted_at is not None:
        raise InvalidCredentialsError()

    user.last_login_at = datetime.now(UTC)
    tokens = await _new_session(session, user, user_agent)
    await session.commit()
    return user, tokens


async def refresh(
    session: AsyncSession, *, refresh_token: str, user_agent: str | None = None
) -> TokenPair:
    row = await users_repo.refresh_token_by_hash(session, token_fingerprint(refresh_token))
    if row is None:
        raise UnauthorizedError("Invalid refresh token")

    if row.revoked_at is not None:
        # Reuse of a rotated token: assume theft, kill the family.
        await users_repo.revoke_family(session, row.family_id)
        await session.commit()
        raise UnauthorizedError("Refresh token has already been used")

    if _as_utc(row.expires_at) <= datetime.now(UTC):
        raise UnauthorizedError("Refresh token has expired")

    user = await users_repo.by_id(session, row.user_id)
    if user is None or not user.is_active or user.deleted_at is not None:
        raise UnauthorizedError("Account is not available")

    raw = new_opaque_token()
    new_row = await users_repo.add_refresh_token(
        session,
        user_id=user.id,
        token_hash=token_fingerprint(raw),
        family_id=row.family_id,
        expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_ttl_days),
        user_agent=(user_agent or "")[:255] or None,
    )
    row.revoked_at = datetime.now(UTC)
    row.replaced_by = new_row.token_hash
    await session.commit()
    return _token_pair(user, raw)


async def logout(
    session: AsyncSession,
    *,
    user: User,
    refresh_token: str | None,
    all_devices: bool = False,
) -> None:
    if all_devices:
        await users_repo.revoke_all_for_user(session, user.id)
        user.token_version += 1
    elif refresh_token:
        row = await users_repo.refresh_token_by_hash(session, token_fingerprint(refresh_token))
        if row and row.user_id == user.id:
            row.revoked_at = datetime.now(UTC)
    await session.commit()


async def request_password_reset(session: AsyncSession, email: str) -> tuple[bool, bool]:
    """Return (acknowledged, delivery_configured). Never reveals whether the account exists."""
    user = await users_repo.by_email(session, email)
    if user is None or user.deleted_at is not None:
        return True, email_service.delivery_configured()

    raw = new_opaque_token(32)
    await users_repo.add_password_reset(
        session,
        user_id=user.id,
        token_hash=token_fingerprint(raw),
        expires_at=datetime.now(UTC) + timedelta(minutes=30),
    )
    await session.commit()
    delivered = email_service.deliver_password_reset(user.email, raw)
    return True, delivered


async def reset_password(session: AsyncSession, *, token: str, new_password: str) -> None:
    row = await users_repo.password_reset_by_hash(session, token_fingerprint(token))
    if row is None or row.used_at is not None:
        raise ValidationAppError("This reset link is invalid or has already been used")
    if _as_utc(row.expires_at) <= datetime.now(UTC):
        raise ValidationAppError("This reset link has expired")

    user = await users_repo.by_id(session, row.user_id)
    if user is None:
        raise ValidationAppError("This reset link is invalid")
    try:
        user.password_hash = hash_password(new_password)
    except PasswordTooLongError as exc:
        raise ValidationAppError(str(exc)) from exc
    user.token_version += 1
    row.used_at = datetime.now(UTC)
    await users_repo.revoke_all_for_user(session, user.id)
    await session.commit()
