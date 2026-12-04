from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import CurrentUser, SessionDep, require_ai
from app.schemas.recipes import (
    GeneratedRecipeRequest,
    IngredientSearchRequest,
    IngredientSearchResponse,
    RatingRequest,
    RatingResponse,
    RecipeDetail,
    RecipeListResponse,
    RecipeSummary,
)
from app.services import recipes as recipes_service

router = APIRouter(prefix="/recipes", tags=["recipes"])


@router.get("", response_model=RecipeListResponse)
async def list_recipes(
    user: CurrentUser,
    session: SessionDep,
    q: str | None = Query(default=None, max_length=120),
    cuisine: str | None = Query(default=None, max_length=60),
    meal_type: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    diet: str | None = Query(default=None, max_length=40),
    max_minutes: int | None = Query(default=None, ge=5, le=480),
    sort: str = Query(default="relevance", pattern="^(relevance|rating|quick|newest)$"),
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0, le=5000),
) -> RecipeListResponse:
    return await recipes_service.list_recipes(
        session,
        user,
        q=q,
        cuisine=cuisine,
        meal_type=meal_type,
        difficulty=difficulty,
        diet_tag=diet,
        max_minutes=max_minutes,
        sort=sort,
        limit=limit,
        offset=offset,
    )


@router.get("/saved", response_model=list[RecipeSummary])
async def saved_recipes(user: CurrentUser, session: SessionDep) -> list[RecipeSummary]:
    return await recipes_service.saved_list(session, user)


@router.post("/search-by-ingredients", response_model=IngredientSearchResponse)
async def search_by_ingredients(
    payload: IngredientSearchRequest, user: CurrentUser, session: SessionDep
) -> IngredientSearchResponse:
    return await recipes_service.search_by_ingredients(session, user, payload)


@router.post(
    "/generate",
    response_model=RecipeDetail,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_ai)],
)
async def generate_recipe(
    payload: GeneratedRecipeRequest, user: CurrentUser, session: SessionDep
) -> RecipeDetail:
    return await recipes_service.generate(session, user, payload)


@router.get("/{recipe_id}", response_model=RecipeDetail)
async def get_recipe(
    recipe_id: uuid.UUID, user: CurrentUser, session: SessionDep
) -> RecipeDetail:
    return await recipes_service.get_detail(session, user, recipe_id)


@router.post("/{recipe_id}/save", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def save_recipe(recipe_id: uuid.UUID, user: CurrentUser, session: SessionDep) -> None:
    await recipes_service.save(session, user, recipe_id)


@router.delete("/{recipe_id}/save", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def unsave_recipe(recipe_id: uuid.UUID, user: CurrentUser, session: SessionDep) -> None:
    await recipes_service.unsave(session, user, recipe_id)


@router.post("/{recipe_id}/rate", response_model=RatingResponse)
async def rate_recipe(
    recipe_id: uuid.UUID, payload: RatingRequest, user: CurrentUser, session: SessionDep
) -> RatingResponse:
    return await recipes_service.rate(session, user, recipe_id, payload.rating)
