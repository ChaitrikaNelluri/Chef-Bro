"""Notification preferences, devices and scheduling entry points."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError, ValidationAppError
from app.models.ops import DeviceToken, Notification, NotificationPreference
from app.models.user import User
from app.notifications import scheduler
from app.schemas.ops import (
    DeviceTokenIn,
    DeviceTokenOut,
    NotificationOut,
    NotificationPreferenceOut,
    NotificationPreferenceUpdate,
)

logger = logging.getLogger("chefbro.notifications")


async def get_preferences(session: AsyncSession, user: User) -> NotificationPreferenceOut:
    prefs = (
        await session.execute(
            select(NotificationPreference).where(NotificationPreference.user_id == user.id)
        )
    ).scalar_one_or_none()
    if prefs is None:
        prefs = NotificationPreference(user_id=user.id)
        session.add(prefs)
        await session.commit()
        await session.refresh(prefs)
    return NotificationPreferenceOut.model_validate(prefs)


async def update_preferences(
    session: AsyncSession, user: User, payload: NotificationPreferenceUpdate
) -> NotificationPreferenceOut:
    prefs = (
        await session.execute(
            select(NotificationPreference).where(NotificationPreference.user_id == user.id)
        )
    ).scalar_one_or_none()
    if prefs is None:
        prefs = NotificationPreference(user_id=user.id)
        session.add(prefs)
        await session.flush()

    data = payload.model_dump(exclude_unset=True)
    if "timezone" in data and data["timezone"]:
        try:
            ZoneInfo(data["timezone"])
        except Exception as exc:
            raise ValidationAppError("Unknown time zone") from exc
    if "categories" in data and data["categories"] is not None:
        allowed = {"breakfast", "lunch", "dinner", "snack", "grocery", "expiry", "prep"}
        data["categories"] = {
            key: bool(value) for key, value in data["categories"].items() if key in allowed
        }
    for field, value in data.items():
        setattr(prefs, field, value)
    await session.commit()
    await session.refresh(prefs)
    return NotificationPreferenceOut.model_validate(prefs)


async def register_device(
    session: AsyncSession, user: User, payload: DeviceTokenIn
) -> DeviceTokenOut:
    existing = (
        await session.execute(select(DeviceToken).where(DeviceToken.token == payload.token))
    ).scalar_one_or_none()
    if existing:
        if existing.user_id != user.id:
            # Device signed into a different account: reassign rather than leak pushes.
            existing.user_id = user.id
        existing.platform = payload.platform
        existing.is_active = True
        existing.last_seen_at = datetime.now(UTC)
    else:
        existing = DeviceToken(
            user_id=user.id,
            token=payload.token,
            platform=payload.platform,
            is_active=True,
            last_seen_at=datetime.now(UTC),
        )
        session.add(existing)
    await session.commit()
    await session.refresh(existing)
    return DeviceTokenOut.model_validate(existing)


async def unregister_device(session: AsyncSession, user: User, token: str) -> None:
    row = (
        await session.execute(
            select(DeviceToken).where(
                DeviceToken.token == token, DeviceToken.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Device token not found")
    row.is_active = False
    await session.commit()


async def list_notifications(
    session: AsyncSession, user: User, state: str | None = None, limit: int = 50
) -> list[NotificationOut]:
    stmt = select(Notification).where(Notification.user_id == user.id)
    if state == "scheduled":
        stmt = stmt.where(Notification.status == "scheduled")
    elif state == "sent":
        stmt = stmt.where(Notification.status == "sent")
    rows = (
        await session.execute(
            stmt.order_by(Notification.scheduled_for.desc()).limit(limit)
        )
    ).scalars().all()
    return [NotificationOut.model_validate(row) for row in rows]


async def enqueue_test(session: AsyncSession, user: User) -> NotificationOut:
    row = Notification(
        user_id=user.id,
        category="prep",
        title="Chef Bro here 👋",
        body="Test reminder: your notifications are wired up. I'll nudge you at meal times.",
        scheduled_for=datetime.now(UTC),
        status="scheduled",
        payload={"source": "test"},
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return NotificationOut.model_validate(row)


async def tick(session: AsyncSession) -> dict:
    return await scheduler.run_once(session)


async def schedule_reminder(
    session: AsyncSession,
    user: User,
    *,
    category: str,
    title: str,
    body: str,
    when: datetime,
    payload: dict | None = None,
) -> NotificationOut:
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    if when < datetime.now(UTC) - timedelta(minutes=1):
        raise ValidationAppError("Reminder time must be in the future")
    row = Notification(
        user_id=user.id,
        category=category,
        title=title[:140],
        body=body[:500],
        scheduled_for=when,
        status="scheduled",
        payload=payload or {},
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return NotificationOut.model_validate(row)


async def upcoming_for_dashboard(session: AsyncSession, user: User, limit: int = 5):
    rows = (
        await session.execute(
            select(Notification)
            .where(Notification.user_id == user.id, Notification.status == "scheduled")
            .order_by(Notification.scheduled_for)
            .limit(limit)
        )
    ).scalars().all()
    return [NotificationOut.model_validate(row) for row in rows]


async def cancel(session: AsyncSession, user: User, notification_id: uuid.UUID) -> None:
    row = (
        await session.execute(
            select(Notification).where(
                Notification.id == notification_id, Notification.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Notification not found")
    row.status = "cancelled"
    await session.commit()
