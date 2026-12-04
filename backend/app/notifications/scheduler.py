"""Notification scheduling and dispatch.

Two steps, deliberately separate:
- materialise: turn plans/pantry facts into `notifications` rows with real timestamps and dedupe keys;
- dispatch: send rows that are due, honouring preferences and quiet hours in the user's time zone.

Calling `run_once` is safe to repeat: dedupe keys prevent duplicates and dispatch only touches
`scheduled` rows.
"""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.kitchen import MealPlan
from app.models.ops import DeviceToken, Notification, NotificationPreference
from app.models.user import User, UserProfile
from app.notifications import fcm
from app.repositories import kitchen as kitchen_repo
from app.repositories import recipes as recipes_repo
from app.services import pantry as pantry_service

logger = logging.getLogger("chefbro.notifications")

MEAL_LABELS = {
    "breakfast": ("Good morning! 🍳", "Your breakfast idea is ready — {recipe}."),
    "lunch": ("Lunch time, Bro 🥗", "Today's lunch is {recipe}. You've got this."),
    "dinner": ("Dinner plan 🍲", "{recipe} is on the menu tonight."),
    "snack": ("Snack o'clock 🍎", "A little something: {recipe}."),
}


def _now() -> datetime:
    return datetime.now(UTC)


def _zone(profile: UserProfile | None) -> ZoneInfo:
    name = (profile.timezone if profile else "UTC") or "UTC"
    try:
        return ZoneInfo(name)
    except Exception:
        return ZoneInfo("UTC")


def in_quiet_hours(prefs: NotificationPreference | None, moment: datetime) -> bool:
    if prefs is None:
        return False
    try:
        start_h, start_m = (int(part) for part in prefs.quiet_hours_start.split(":"))
        end_h, end_m = (int(part) for part in prefs.quiet_hours_end.split(":"))
    except (ValueError, AttributeError):
        return False
    start = time(hour=start_h, minute=start_m)
    end = time(hour=end_h, minute=end_m)
    current = moment.time()
    if start == end:
        return False
    if start < end:
        return start <= current < end
    return current >= start or current < end


def _quiet_end(prefs: NotificationPreference, local_now: datetime) -> datetime:
    try:
        hour, minute = (int(part) for part in prefs.quiet_hours_end.split(":"))
    except (ValueError, AttributeError):
        hour, minute = 7, 0
    candidate = local_now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate <= local_now:
        candidate += timedelta(days=1)
    return candidate


def _existing_keys(rows: list[Notification]) -> set[str]:
    keys: set[str] = set()
    for row in rows:
        if isinstance(row.payload, dict) and row.payload.get("dedupe_key"):
            keys.add(str(row.payload["dedupe_key"]))
    return keys


async def materialise_for_user(session: AsyncSession, user: User) -> int:
    """Create today's meal reminders and expiry alerts (idempotent)."""
    prefs = (
        await session.execute(
            select(NotificationPreference).where(NotificationPreference.user_id == user.id)
        )
    ).scalar_one_or_none()
    if prefs is None or not prefs.enabled:
        return 0

    zone = _zone(user.profile)
    local_now = datetime.now(zone)
    today = local_now.date()
    window_start = datetime.combine(today, time(0, 0), tzinfo=zone) - timedelta(hours=6)
    recent = (
        await session.execute(
            select(Notification).where(
                Notification.user_id == user.id,
                Notification.scheduled_for >= window_start.astimezone(UTC),
            )
        )
    ).scalars().all()
    keys = _existing_keys(list(recent))
    created = 0

    preferences = prefs.categories or {}
    times = (user.profile.preferred_meal_times if user.profile else {}) or {}

    plans = await kitchen_repo.plans_in_range(session, user.id, today, today)
    for plan in plans:
        for item in plan.items:
            if item.plan_date != today or item.is_completed:
                continue
            slot = item.meal_type
            if not preferences.get(slot, False):
                continue
            label, template = MEAL_LABELS.get(slot, ("Chef Bro", "{recipe} is ready to cook."))
            recipe = await recipes_repo.get(session, item.recipe_id)
            if recipe is None:
                continue
            default_times = {"breakfast": "08:00", "lunch": "13:00", "dinner": "20:00"}
            hhmm = str(times.get(slot) or default_times.get(slot, "12:00"))
            try:
                hour, minute = (int(part) for part in hhmm.split(":"))
            except ValueError:
                hour, minute = 12, 0
            when_local = datetime.combine(today, time(hour, minute), tzinfo=zone) - timedelta(minutes=30)
            key = f"meal:{today.isoformat()}:{slot}"
            if key in keys or when_local < local_now - timedelta(hours=1):
                continue
            session.add(
                Notification(
                    user_id=user.id,
                    category=slot,
                    title=label,
                    body=template.format(recipe=recipe.name),
                    scheduled_for=when_local.astimezone(UTC),
                    status="scheduled",
                    payload={"dedupe_key": key, "recipe_id": str(recipe.id), "meal_type": slot},
                )
            )
            created += 1

    if preferences.get("expiry", False):
        soon = [
            item
            for item in await kitchen_repo.pantry_items(session, user.id)
            if item.expiry_date and 0 <= (item.expiry_date - today).days <= 2
        ]
        for item in soon:
            key = f"expiry:{item.id}:{today.isoformat()}"
            if key in keys:
                continue
            when_local = datetime.combine(today, time(9, 0), tzinfo=zone)
            if when_local < local_now:
                when_local = local_now + timedelta(minutes=5)
            session.add(
                Notification(
                    user_id=user.id,
                    category="expiry",
                    title="Use it before it goes 🥕",
                    body=f"Your {item.name} is close to its expiry date. Want it in tonight's dinner?",
                    scheduled_for=when_local.astimezone(UTC),
                    status="scheduled",
                    payload={"dedupe_key": key, "pantry_item_id": str(item.id)},
                )
            )
            created += 1

    await session.commit()
    return created


async def dispatch_due(session: AsyncSession, *, limit: int = 50) -> dict:
    """Send due notifications. Returns counters for logging/monitoring."""
    now = _now()
    due = (
        await session.execute(
            select(Notification)
            .where(Notification.status == "scheduled", Notification.scheduled_for <= now)
            .order_by(Notification.scheduled_for)
            .limit(limit)
        )
    ).scalars().all()

    stats = {"checked": len(due), "sent": 0, "outbox": 0, "cancelled": 0, "failed": 0}
    for row in due:
        prefs = (
            await session.execute(
                select(NotificationPreference).where(NotificationPreference.user_id == row.user_id)
            )
        ).scalar_one_or_none()
        profile = (
            await session.execute(
                select(UserProfile).where(UserProfile.user_id == row.user_id)
            )
        ).scalar_one_or_none()
        zone = _zone(profile)
        scheduled = (
            row.scheduled_for
            if row.scheduled_for.tzinfo is not None
            else row.scheduled_for.replace(tzinfo=UTC)
        )
        local_now = scheduled.astimezone(zone)

        if prefs is None or not prefs.enabled or not (prefs.categories or {}).get(row.category, False):
            row.status = "cancelled"
            row.failure_reason = "preferences_disabled"
            row.sent_at = now
            stats["cancelled"] += 1
            continue

        if in_quiet_hours(prefs, local_now):
            row.scheduled_for = _quiet_end(prefs, local_now).astimezone(UTC)
            row.failure_reason = "deferred_quiet_hours"
            stats["cancelled"] += 1
            continue

        tokens = (
            await session.execute(
                select(DeviceToken).where(
                    DeviceToken.user_id == row.user_id, DeviceToken.is_active.is_(True)
                )
            )
        ).scalars().all()
        result = await fcm.send_push(
            [token.token for token in tokens],
            title=row.title,
            body=row.body,
            data={"category": row.category, **{k: str(v) for k, v in (row.payload or {}).items()}},
        )
        row.attempts += 1
        if result.delivered:
            row.status = "sent"
            row.sent_at = now
            row.failure_reason = None
            stats["sent"] += 1
        elif result.reason in {"fcm_not_configured", "no_device_tokens"}:
            # Honest state: the reminder exists, delivery was not possible.
            row.status = "outbox"
            row.failure_reason = result.reason
            stats["outbox"] += 1
        elif result.reason == "invalid_device_tokens":
            for token in tokens:
                if token.token in (result.invalid_tokens or []):
                    token.is_active = False
            row.status = "failed"
            row.failure_reason = "invalid_device_tokens"
            stats["failed"] += 1
        else:
            row.status = "failed"
            row.failure_reason = result.reason or "send_failed"
            stats["failed"] += 1

    await session.commit()
    return stats


async def run_once(session: AsyncSession) -> dict:
    """One scheduler tick: materialise for users that have plans or expiring items, then dispatch."""
    users = (await session.execute(select(User).where(User.is_active.is_(True)))).scalars().all()
    created = 0
    for user in users[:200]:
        try:
            created += await materialise_for_user(session, user)
        except Exception:
            logger.exception("materialise_failed user=%s", user.id)
    stats = await dispatch_due(session)
    stats["created"] = created
    return stats


async def expiring_items_today(session: AsyncSession, user: User) -> list:
    alerts = await pantry_service.alerts(session, user)
    return alerts.expiring_soon + alerts.expired


async def plan_for_date(session: AsyncSession, user: User, day: date) -> MealPlan | None:
    plans = await kitchen_repo.plans_in_range(session, user.id, day, day)
    return plans[0] if plans else None
