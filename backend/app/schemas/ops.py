from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.recipes import RecipeSummary

NotificationCategory = Literal["breakfast", "lunch", "dinner", "snack", "grocery", "expiry", "prep"]


class NotificationPreferenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    enabled: bool
    categories: dict[str, bool]
    quiet_hours_start: str
    quiet_hours_end: str
    timezone: str


class NotificationPreferenceUpdate(BaseModel):
    enabled: bool | None = None
    categories: dict[str, bool] | None = None
    quiet_hours_start: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    quiet_hours_end: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    timezone: str | None = Field(default=None, max_length=64)


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    category: str
    title: str
    body: str
    scheduled_for: datetime
    sent_at: datetime | None
    status: str
    payload: dict = Field(default_factory=dict)


class DeviceTokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=255)
    platform: Literal["web", "android", "ios"] = "web"


class DeviceTokenOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    token: str
    platform: str
    is_active: bool


class IngredientCandidate(BaseModel):
    name: str
    confidence: float = Field(ge=0, le=1)
    note: str | None = None


class VisionAnalysisOut(BaseModel):
    upload_id: uuid.UUID
    candidates: list[IngredientCandidate]
    uncertainties: list[str]
    suggested_recipes: list[RecipeSummary] = Field(default_factory=list)
    disclaimer: str


class ConfirmIngredientsRequest(BaseModel):
    confirmed: list[str] = Field(default_factory=list, max_length=30)
    rejected: list[str] = Field(default_factory=list, max_length=30)


class CookingStepOut(BaseModel):
    index: int
    text: str
    duration_seconds: int | None
    tip: str | None
    ingredients: list[str] = Field(default_factory=list)


class CookingSessionOut(BaseModel):
    id: uuid.UUID
    recipe_id: uuid.UUID
    recipe_name: str
    servings: int
    current_step: int
    completed_steps: list[int]
    status: str
    steps: list[CookingStepOut]
    checklist: list[dict]
    total_steps: int


class CookingSessionCreate(BaseModel):
    recipe_id: uuid.UUID
    servings: int = Field(default=2, ge=1, le=20)


class CookingSessionUpdate(BaseModel):
    current_step: int | None = Field(default=None, ge=0, le=200)
    completed_steps: list[int] | None = None
    status: Literal["active", "paused", "abandoned"] | None = None


class CookingQuestion(BaseModel):
    question: str = Field(min_length=2, max_length=500)


class CookingAnswer(BaseModel):
    answer: str
    citations: list[dict] = Field(default_factory=list)


class CompleteCookingResponse(BaseModel):
    ok: bool
    history_id: uuid.UUID
    duration_seconds: int | None
