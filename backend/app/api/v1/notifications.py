from __future__ import annotations

import uuid

from fastapi import APIRouter, Query, status

from app.core.config import settings
from app.core.deps import CurrentUser, SessionDep
from app.core.errors import ForbiddenError
from app.schemas.ops import (
    DeviceTokenIn,
    DeviceTokenOut,
    NotificationOut,
    NotificationPreferenceOut,
    NotificationPreferenceUpdate,
)
from app.services import notifications as notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut])
async def list_notifications(
    user: CurrentUser,
    session: SessionDep,
    state: str | None = Query(default=None, pattern="^(scheduled|sent)$"),
) -> list[NotificationOut]:
    return await notification_service.list_notifications(session, user, state=state)


@router.get("/preferences", response_model=NotificationPreferenceOut)
async def get_preferences(user: CurrentUser, session: SessionDep) -> NotificationPreferenceOut:
    return await notification_service.get_preferences(session, user)


@router.put("/preferences", response_model=NotificationPreferenceOut)
async def update_preferences(
    payload: NotificationPreferenceUpdate, user: CurrentUser, session: SessionDep
) -> NotificationPreferenceOut:
    return await notification_service.update_preferences(session, user, payload)


@router.post("/devices", response_model=DeviceTokenOut, status_code=status.HTTP_201_CREATED)
async def register_device(
    payload: DeviceTokenIn, user: CurrentUser, session: SessionDep
) -> DeviceTokenOut:
    return await notification_service.register_device(session, user, payload)


@router.delete("/devices/{token}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def unregister_device(token: str, user: CurrentUser, session: SessionDep) -> None:
    await notification_service.unregister_device(session, user, token)


@router.post("/test", response_model=NotificationOut, status_code=status.HTTP_201_CREATED)
async def send_test(user: CurrentUser, session: SessionDep) -> NotificationOut:
    return await notification_service.enqueue_test(session, user)


@router.post("/dispatch-now")
async def dispatch_now(user: CurrentUser, session: SessionDep) -> dict:
    """Development helper: run one scheduler tick immediately."""
    if settings.is_production and not user.is_admin:
        raise ForbiddenError("Manual dispatch is disabled in production")
    return await notification_service.tick(session)


@router.delete("/{notification_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def cancel_notification(
    notification_id: uuid.UUID, user: CurrentUser, session: SessionDep
) -> None:
    await notification_service.cancel(session, user, notification_id)
