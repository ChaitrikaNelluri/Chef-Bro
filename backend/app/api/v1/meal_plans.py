from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Query, status

from app.core.deps import CurrentUser, SessionDep
from app.schemas.kitchen import (
    GroceryListCreate,
    GroceryListOut,
    MealPlanCreate,
    MealPlanItemIn,
    MealPlanItemUpdate,
    MealPlanOut,
    MealPlanUpdate,
)
from app.services import grocery as grocery_service
from app.services import meal_plans as meal_plan_service

router = APIRouter(prefix="/meal-plans", tags=["meal plans"])


@router.get("", response_model=list[MealPlanOut])
async def list_plans(
    user: CurrentUser,
    session: SessionDep,
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
) -> list[MealPlanOut]:
    return await meal_plan_service.list_plans(session, user, start, end)


@router.get("/current", response_model=MealPlanOut | None)
async def current_plan(user: CurrentUser, session: SessionDep) -> MealPlanOut | None:
    return await meal_plan_service.current_plan(session, user)


@router.post("", response_model=MealPlanOut, status_code=status.HTTP_201_CREATED)
async def create_plan(
    payload: MealPlanCreate, user: CurrentUser, session: SessionDep
) -> MealPlanOut:
    return await meal_plan_service.create_plan(session, user, payload)


@router.get("/{plan_id}", response_model=MealPlanOut)
async def get_plan(plan_id: uuid.UUID, user: CurrentUser, session: SessionDep) -> MealPlanOut:
    return await meal_plan_service.get_plan(session, user, plan_id)


@router.put("/{plan_id}", response_model=MealPlanOut)
async def update_plan(
    plan_id: uuid.UUID, payload: MealPlanUpdate, user: CurrentUser, session: SessionDep
) -> MealPlanOut:
    return await meal_plan_service.update_plan(session, user, plan_id, payload)


@router.delete("/{plan_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def delete_plan(plan_id: uuid.UUID, user: CurrentUser, session: SessionDep) -> None:
    await meal_plan_service.delete_plan(session, user, plan_id)


@router.post("/{plan_id}/items", response_model=MealPlanOut, status_code=status.HTTP_201_CREATED)
async def add_item(
    plan_id: uuid.UUID, payload: MealPlanItemIn, user: CurrentUser, session: SessionDep
) -> MealPlanOut:
    return await meal_plan_service.add_item(session, user, plan_id, payload)


@router.put("/{plan_id}/items/{item_id}", response_model=MealPlanOut)
async def update_item(
    plan_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: MealPlanItemUpdate,
    user: CurrentUser,
    session: SessionDep,
) -> MealPlanOut:
    return await meal_plan_service.update_item(session, user, plan_id, item_id, payload)


@router.delete("/{plan_id}/items/{item_id}", response_model=MealPlanOut)
async def delete_item(
    plan_id: uuid.UUID, item_id: uuid.UUID, user: CurrentUser, session: SessionDep
) -> MealPlanOut:
    return await meal_plan_service.delete_item(session, user, plan_id, item_id)


@router.post(
    "/{plan_id}/grocery-list", response_model=GroceryListOut, status_code=status.HTTP_201_CREATED
)
async def grocery_from_plan(
    plan_id: uuid.UUID, user: CurrentUser, session: SessionDep, name: str | None = Query(default=None)
) -> GroceryListOut:
    await meal_plan_service.get_plan(session, user, plan_id)  # ownership check
    return await grocery_service.create_list(
        session, user, GroceryListCreate(name=name, meal_plan_id=plan_id)
    )
