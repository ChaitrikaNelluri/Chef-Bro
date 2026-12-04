"""User, token and preference queries."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ops import NotificationPreference
from app.models.user import (
    Allergy,
    PasswordResetToken,
    RefreshToken,
    User,
    UserPreference,
    UserProfile,
)


async def by_email(session: AsyncSession, email: str) -> User | None:
    return (
        await session.execute(select(User).where(User.email == email.strip().lower()))
    ).scalar_one_or_none()


async def by_id(session: AsyncSession, user_id: uuid.UUID) -> User | None:
    return (await session.execute(select(User).where(User.id == user_id))).scalar_one_or_none()


async def create_user(
    session: AsyncSession, *, email: str, password_hash: str, display_name: str
) -> User:
    user = User(email=email.strip().lower(), password_hash=password_hash)
    session.add(user)
    await session.flush()
    session.add(UserProfile(user_id=user.id, display_name=display_name))
    session.add(UserPreference(user_id=user.id))
    session.add(NotificationPreference(user_id=user.id))
    await session.flush()
    return user


async def add_refresh_token(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    token_hash: str,
    family_id: uuid.UUID,
    expires_at: datetime,
    user_agent: str | None,
) -> RefreshToken:
    row = RefreshToken(
        user_id=user_id,
        token_hash=token_hash,
        family_id=family_id,
        expires_at=expires_at,
        user_agent=user_agent,
        created_at=datetime.now(UTC),
    )
    session.add(row)
    await session.flush()
    return row


async def refresh_token_by_hash(session: AsyncSession, token_hash: str) -> RefreshToken | None:
    return (
        await session.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    ).scalar_one_or_none()


async def revoke_family(session: AsyncSession, family_id: uuid.UUID) -> int:
    rows = (
        await session.execute(
            select(RefreshToken).where(
                RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None)
            )
        )
    ).scalars().all()
    now = datetime.now(UTC)
    for row in rows:
        row.revoked_at = now
    await session.flush()
    return len(rows)


async def revoke_all_for_user(session: AsyncSession, user_id: uuid.UUID) -> None:
    rows = (
        await session.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)
            )
        )
    ).scalars().all()
    now = datetime.now(UTC)
    for row in rows:
        row.revoked_at = now
    await session.flush()


async def add_password_reset(
    session: AsyncSession, *, user_id: uuid.UUID, token_hash: str, expires_at: datetime
) -> PasswordResetToken:
    row = PasswordResetToken(
        user_id=user_id, token_hash=token_hash, expires_at=expires_at, created_at=datetime.now(UTC)
    )
    session.add(row)
    await session.flush()
    return row


async def password_reset_by_hash(session: AsyncSession, token_hash: str) -> PasswordResetToken | None:
    return (
        await session.execute(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        )
    ).scalar_one_or_none()


async def list_allergies(session: AsyncSession, user_id: uuid.UUID) -> list[Allergy]:
    return list(
        (
            await session.execute(
                select(Allergy).where(Allergy.user_id == user_id).order_by(Allergy.ingredient_name)
            )
        )
        .scalars()
        .all()
    )
