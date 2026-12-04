from __future__ import annotations

import uuid

from fastapi import APIRouter, status

from app.core.deps import CurrentUser, SessionDep
from app.schemas.kitchen import (
    GroceryItemIn,
    GroceryItemUpdate,
    GroceryListCreate,
    GroceryListOut,
    GroceryListSummary,
    GroceryListUpdate,
)
from app.services import grocery as grocery_service

router = APIRouter(prefix="/grocery-lists", tags=["grocery"])


@router.get("", response_model=list[GroceryListSummary])
async def list_lists(user: CurrentUser, session: SessionDep) -> list[GroceryListSummary]:
    return await grocery_service.list_lists(session, user)


@router.post("", response_model=GroceryListOut, status_code=status.HTTP_201_CREATED)
async def create_list(
    payload: GroceryListCreate, user: CurrentUser, session: SessionDep
) -> GroceryListOut:
    return await grocery_service.create_list(session, user, payload)


@router.get("/{list_id}", response_model=GroceryListOut)
async def get_list(list_id: uuid.UUID, user: CurrentUser, session: SessionDep) -> GroceryListOut:
    return await grocery_service.get_list(session, user, list_id)


@router.put("/{list_id}", response_model=GroceryListOut)
async def update_list(
    list_id: uuid.UUID, payload: GroceryListUpdate, user: CurrentUser, session: SessionDep
) -> GroceryListOut:
    return await grocery_service.update_list(session, user, list_id, payload)


@router.delete("/{list_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def delete_list(list_id: uuid.UUID, user: CurrentUser, session: SessionDep) -> None:
    await grocery_service.delete_list(session, user, list_id)


@router.post("/{list_id}/items", response_model=GroceryListOut, status_code=status.HTTP_201_CREATED)
async def add_item(
    list_id: uuid.UUID, payload: GroceryItemIn, user: CurrentUser, session: SessionDep
) -> GroceryListOut:
    return await grocery_service.add_item(session, user, list_id, payload)


@router.put("/{list_id}/items/{item_id}", response_model=GroceryListOut)
async def update_item(
    list_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: GroceryItemUpdate,
    user: CurrentUser,
    session: SessionDep,
) -> GroceryListOut:
    return await grocery_service.update_item(session, user, list_id, item_id, payload)


@router.delete("/{list_id}/items/{item_id}", response_model=GroceryListOut)
async def delete_item(
    list_id: uuid.UUID, item_id: uuid.UUID, user: CurrentUser, session: SessionDep
) -> GroceryListOut:
    return await grocery_service.delete_item(session, user, list_id, item_id)
