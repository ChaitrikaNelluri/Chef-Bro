from __future__ import annotations

import uuid

from fastapi import APIRouter, status

from app.core.deps import CurrentUser, SessionDep
from app.schemas.kitchen import (
    PantryAlerts,
    PantryItemIn,
    PantryItemOut,
    PantryItemUpdate,
    PantrySuggestion,
)
from app.services import pantry as pantry_service

router = APIRouter(prefix="/pantry", tags=["pantry"])


@router.get("/items", response_model=list[PantryItemOut])
async def list_items(user: CurrentUser, session: SessionDep) -> list[PantryItemOut]:
    return await pantry_service.list_items(session, user)


@router.post("/items", response_model=PantryItemOut, status_code=status.HTTP_201_CREATED)
async def add_item(
    payload: PantryItemIn, user: CurrentUser, session: SessionDep
) -> PantryItemOut:
    return await pantry_service.add_item(session, user, payload)


@router.put("/items/{item_id}", response_model=PantryItemOut)
async def update_item(
    item_id: uuid.UUID, payload: PantryItemUpdate, user: CurrentUser, session: SessionDep
) -> PantryItemOut:
    return await pantry_service.update_item(session, user, item_id, payload)


@router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def delete_item(item_id: uuid.UUID, user: CurrentUser, session: SessionDep) -> None:
    await pantry_service.delete_item(session, user, item_id)


@router.get("/alerts", response_model=PantryAlerts)
async def alerts(user: CurrentUser, session: SessionDep) -> PantryAlerts:
    return await pantry_service.alerts(session, user)


@router.get("/suggestions", response_model=list[PantrySuggestion])
async def suggestions(user: CurrentUser, session: SessionDep) -> list[PantrySuggestion]:
    return await pantry_service.suggestions(session, user)
