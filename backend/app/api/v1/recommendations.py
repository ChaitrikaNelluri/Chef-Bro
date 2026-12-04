from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete

from app.core.deps import CurrentUser, SessionDep
from app.models.ops import RecommendationEvent
from app.schemas.recipes import RecipeSummary
from app.services import recipes as recipes_service

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


class RecommendationItem(BaseModel):
    recipe: RecipeSummary
    score: float
    components: dict[str, float]
    reasons: list[str]
    matched_ingredients: list[str]
    missing_ingredients: list[str]


class RecommendationResponse(BaseModel):
    items: list[RecommendationItem]
    weights: dict[str, float]
    weights_total: float
    context: dict


class FeedbackRequest(BaseModel):
    recipe_id: uuid.UUID | None = None
    event: Literal["view", "save", "rate", "cook", "reject", "accept"]
    score: float | None = Field(default=None, ge=0, le=1)
    context: dict = Field(default_factory=dict)


@router.get("", response_model=RecommendationResponse)
async def get_recommendations(
    user: CurrentUser,
    session: SessionDep,
    limit: int = Query(default=10, ge=1, le=30),
    meal_type: str | None = Query(default=None),
    max_minutes: int | None = Query(default=None, ge=5, le=480),
    use_pantry: bool = Query(default=True),
) -> RecommendationResponse:
    result = await recipes_service.recommendations(
        session, user, limit=limit, meal_type=meal_type, max_minutes=max_minutes, use_pantry=use_pantry
    )
    return RecommendationResponse(**result)


@router.post("/feedback", status_code=202)
async def feedback(
    payload: FeedbackRequest, user: CurrentUser, session: SessionDep
) -> dict:
    if not (user.preferences and user.preferences.personalization_enabled):
        return {"recorded": False, "reason": "personalization_disabled"}
    session.add(
        RecommendationEvent(
            user_id=user.id,
            recipe_id=payload.recipe_id,
            event=payload.event,
            score=payload.score,
            context=payload.context,
            created_at=datetime.now(UTC),
        )
    )
    await session.commit()
    return {"recorded": True}


@router.post("/reset", status_code=200)
async def reset_personalization(user: CurrentUser, session: SessionDep) -> dict:
    await session.execute(delete(RecommendationEvent).where(RecommendationEvent.user_id == user.id))
    await session.commit()
    return {"ok": True, "detail": "Interaction history cleared for this account."}
