from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

COOKING_EXPERIENCE = Literal["beginner", "intermediate", "advanced", "professional"]
FITNESS_GOAL = Literal["lose_weight", "maintain", "gain_muscle", "eat_healthier", "manage_condition"]
DIETARY_PATTERN = Literal[
    "omnivore", "vegetarian", "vegan", "pescatarian", "eggetarian", "halal", "kosher", "jain"
]


class AllergyIn(BaseModel):
    ingredient_name: str = Field(min_length=2, max_length=80)
    severity: Literal["strict", "moderate", "mild"] = "strict"
    note: str | None = Field(default=None, max_length=255)

    @field_validator("ingredient_name")
    @classmethod
    def _normalise(cls, value: str) -> str:
        return " ".join(value.strip().lower().split())


class AllergyOut(AllergyIn):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    display_name: str
    age: int | None
    cooking_experience: str
    household_size: int
    daily_food_budget: float | None
    currency: str
    fitness_goal: str
    timezone: str
    preferred_meal_times: dict
    onboarding_completed: bool


class ProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    age: int | None = Field(default=None, ge=13, le=120)
    cooking_experience: COOKING_EXPERIENCE | None = None
    household_size: int | None = Field(default=None, ge=1, le=20)
    daily_food_budget: float | None = Field(default=None, ge=0, le=1_000_000)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    fitness_goal: FITNESS_GOAL | None = None
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    preferred_meal_times: dict[str, str] | None = None
    onboarding_completed: bool | None = None


class PreferencesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    dietary_pattern: str
    preferred_cuisines: list[str]
    excluded_ingredients: list[str]
    max_prep_minutes: int
    nutrition_targets: dict
    personalization_enabled: bool


class PreferencesUpdate(BaseModel):
    dietary_pattern: DIETARY_PATTERN | None = None
    preferred_cuisines: list[str] | None = Field(default=None, max_length=20)
    excluded_ingredients: list[str] | None = Field(default=None, max_length=50)
    max_prep_minutes: int | None = Field(default=None, ge=5, le=480)
    nutrition_targets: dict[str, float] | None = None
    personalization_enabled: bool | None = None

    @field_validator("excluded_ingredients")
    @classmethod
    def _normalise_exclusions(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return sorted({" ".join(item.strip().lower().split()) for item in value if item.strip()})


class MeOut(BaseModel):
    id: uuid.UUID
    email: str
    created_at: datetime
    profile: ProfileOut
    preferences: PreferencesOut
    allergies: list[AllergyOut]


class MeUpdate(BaseModel):
    profile: ProfileUpdate | None = None
    preferences: PreferencesUpdate | None = None


class AccountDeleteRequest(BaseModel):
    password: str = Field(min_length=1, max_length=72)


class ExportResponse(BaseModel):
    export: dict
