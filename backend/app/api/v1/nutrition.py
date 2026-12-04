from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query

from app.core.deps import CurrentUser, SessionDep
from app.schemas.nutrition import (
    DailyNutrition,
    FoodSearchResponse,
    NutritionRequest,
    NutritionResult,
    WeeklyNutrition,
)
from app.services import nutrition as nutrition_service
from app.services import users as users_service

router = APIRouter(prefix="/nutrition", tags=["nutrition"])


@router.post("/calculate", response_model=NutritionResult)
async def calculate(
    payload: NutritionRequest, user: CurrentUser, session: SessionDep
) -> NutritionResult:
    return await nutrition_service.calculate(session, payload)


@router.get("/daily", response_model=DailyNutrition)
async def daily(
    user: CurrentUser,
    session: SessionDep,
    day: date | None = Query(default=None, alias="date"),
) -> DailyNutrition:
    target = day or users_service.today_for(user)
    return await nutrition_service.daily(session, user, target)


@router.get("/weekly", response_model=WeeklyNutrition)
async def weekly(
    user: CurrentUser,
    session: SessionDep,
    start: date | None = Query(default=None),
) -> WeeklyNutrition:
    begin = start or users_service.today_for(user)
    return await nutrition_service.weekly(session, user, begin)


@router.get("/foods", response_model=FoodSearchResponse)
async def search_foods(
    user: CurrentUser,
    session: SessionDep,
    q: str = Query(default="", max_length=80),
    limit: int = Query(default=20, ge=1, le=50),
) -> FoodSearchResponse:
    return await nutrition_service.search_foods(session, q, limit=limit)
