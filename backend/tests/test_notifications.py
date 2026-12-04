from __future__ import annotations

import uuid as uuid_module
from datetime import UTC, date, datetime

from sqlalchemy import select

from app.models.ops import Notification, NotificationPreference
from app.notifications.scheduler import dispatch_due, in_quiet_hours, materialise_for_user
from app.repositories import users as users_repo


async def test_default_preferences_are_sensible(client, make_user):
    account = await make_user()
    response = await client.get("/api/v1/notifications/preferences", headers=account["headers"])
    assert response.status_code == 200
    body = response.json()
    assert body["enabled"] is True
    assert body["categories"]["lunch"] is True
    assert body["quiet_hours_start"] == "22:00"


async def test_preferences_update_validates_timezone(client, make_user):
    account = await make_user()
    bad = await client.put(
        "/api/v1/notifications/preferences",
        json={"timezone": "Mars/Olympus"},
        headers=account["headers"],
    )
    assert bad.status_code == 422

    good = await client.put(
        "/api/v1/notifications/preferences",
        json={"timezone": "Asia/Kolkata", "quiet_hours_start": "23:00", "categories": {"lunch": False}},
        headers=account["headers"],
    )
    assert good.status_code == 200
    assert good.json()["timezone"] == "Asia/Kolkata"
    assert good.json()["categories"]["lunch"] is False


def test_quiet_hours_handles_overnight_windows():
    prefs = NotificationPreference(
        enabled=True,
        categories={},
        quiet_hours_start="22:00",
        quiet_hours_end="07:00",
        timezone="UTC",
    )
    assert in_quiet_hours(prefs, datetime(2026, 1, 1, 23, 30, tzinfo=UTC)) is True
    assert in_quiet_hours(prefs, datetime(2026, 1, 1, 6, 30, tzinfo=UTC)) is True
    assert in_quiet_hours(prefs, datetime(2026, 1, 1, 12, 0, tzinfo=UTC)) is False


def test_quiet_hours_same_day_window():
    prefs = NotificationPreference(
        enabled=True,
        categories={},
        quiet_hours_start="13:00",
        quiet_hours_end="15:00",
        timezone="UTC",
    )
    assert in_quiet_hours(prefs, datetime(2026, 1, 1, 14, 0, tzinfo=UTC)) is True
    assert in_quiet_hours(prefs, datetime(2026, 1, 1, 16, 0, tzinfo=UTC)) is False


async def test_scheduler_materialises_once_and_dispatches_to_outbox(
    client, make_user, session_factory
):
    account = await make_user()
    today = date.today()
    plan = await client.post(
        "/api/v1/meal-plans",
        json={"start_date": today.isoformat(), "days": 1, "meal_types": ["lunch"]},
        headers=account["headers"],
    )
    assert plan.status_code == 201, plan.text
    device = await client.post(
        "/api/v1/notifications/devices",
        json={"token": "scheduler-test-token-1234", "platform": "android"},
        headers=account["headers"],
    )
    assert device.status_code == 201

    async with session_factory() as session:
        user = await users_repo.by_id(session, uuid_module.UUID(account["id"]))
        assert user is not None
        # Make the reminder due now so dispatch has something to do.
        prefs = (
            await session.execute(
                select(NotificationPreference).where(NotificationPreference.user_id == user.id)
            )
        ).scalar_one()
        prefs.timezone = "UTC"
        # Disable quiet hours for this test: the default 22:00-07:00 window would defer every
        # reminder when the suite runs at night UTC. Quiet hours have their own test above.
        prefs.quiet_hours_start = "00:00"
        prefs.quiet_hours_end = "00:00"
        # Schedule at the very end of the day so the reminder is still in the future regardless
        # of when the suite runs.
        if user.profile is not None:
            user.profile.preferred_meal_times = {"lunch": "23:59"}
        await session.commit()

        created_first = await materialise_for_user(session, user)
        created_second = await materialise_for_user(session, user)
        assert created_first >= 1
        assert created_second == 0, "reminders must not duplicate on repeated ticks"

        rows = (
            await session.execute(select(Notification).where(Notification.user_id == user.id))
        ).scalars().all()
        assert rows
        for row in rows:
            row.scheduled_for = datetime.now(UTC)
        await session.commit()

        stats = await dispatch_due(session)
        assert stats["checked"] >= 1
        # FCM is not configured in tests: delivery must be recorded as outbox, never "sent".
        assert stats["sent"] == 0
        assert stats["outbox"] >= 1

        refreshed = (
            await session.execute(select(Notification).where(Notification.user_id == user.id))
        ).scalars().all()
        assert all(row.status in {"outbox", "cancelled"} for row in refreshed)
        assert any(row.failure_reason == "fcm_not_configured" for row in refreshed)


async def test_device_registration_is_deduplicated(client, make_user):
    account = await make_user()
    payload = {"token": "device-token-abcdef123456", "platform": "android"}
    first = await client.post(
        "/api/v1/notifications/devices", json=payload, headers=account["headers"]
    )
    assert first.status_code == 201
    second = await client.post(
        "/api/v1/notifications/devices",
        json={"token": payload["token"], "platform": "web"},
        headers=account["headers"],
    )
    assert second.status_code == 201
    assert second.json()["id"] == first.json()["id"]
    assert second.json()["platform"] == "web"


async def test_test_reminder_is_scheduled_and_can_be_cancelled(client, make_user):
    account = await make_user()
    created = await client.post("/api/v1/notifications/test", headers=account["headers"])
    assert created.status_code == 201
    body = created.json()
    assert body["status"] == "scheduled"

    listing = await client.get(
        "/api/v1/notifications?state=scheduled", headers=account["headers"]
    )
    assert body["id"] in [item["id"] for item in listing.json()]

    cancelled = await client.delete(
        f"/api/v1/notifications/{body['id']}", headers=account["headers"]
    )
    assert cancelled.status_code == 204


async def test_manual_dispatch_runs_in_development(client, make_user):
    account = await make_user()
    response = await client.post("/api/v1/notifications/dispatch-now", headers=account["headers"])
    assert response.status_code == 200
    assert "created" in response.json()
