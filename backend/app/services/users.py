"""User profile, preferences, allergies, export and deletion."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import delete as sa_delete
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, InvalidCredentialsError, NotFoundError
from app.core.security import verify_password
from app.models.catalog import RecipeRating, SavedRecipe
from app.models.chat import ChatMessage, Conversation
from app.models.kitchen import MealLog
from app.models.ops import CookingHistory, RecommendationEvent
from app.models.user import Allergy, User, UserPreference, UserProfile
from app.repositories import kitchen as kitchen_repo
from app.repositories import users as users_repo
from app.schemas.users import (
    AllergyIn,
    AllergyOut,
    MeOut,
    PreferencesOut,
    PreferencesUpdate,
    ProfileOut,
    ProfileUpdate,
)


def _profile_out(profile: UserProfile) -> ProfileOut:
    return ProfileOut.model_validate(profile)


def _prefs_out(prefs: UserPreference) -> PreferencesOut:
    return PreferencesOut.model_validate(prefs)


def me_out(user: User) -> MeOut:
    return MeOut(
        id=user.id,
        email=user.email,
        created_at=user.created_at,
        profile=_profile_out(user.profile),
        preferences=_prefs_out(user.preferences),
        allergies=[AllergyOut.model_validate(a) for a in user.allergies],
    )


async def ensure_children(
    session: AsyncSession, user: User
) -> tuple[UserProfile, UserPreference]:
    """Return the user's profile and preferences, creating them if missing (idempotent).

    Queried explicitly rather than through the relationship attribute: an async session cannot
    trigger a lazy load on attribute access, so relying on `user.profile` would raise
    MissingGreenlet for a freshly created account.
    """
    profile = (
        await session.execute(select(UserProfile).where(UserProfile.user_id == user.id))
    ).scalar_one_or_none()
    if profile is None:
        profile = UserProfile(user_id=user.id, display_name=user.email.split("@")[0])
        session.add(profile)
    prefs = (
        await session.execute(select(UserPreference).where(UserPreference.user_id == user.id))
    ).scalar_one_or_none()
    if prefs is None:
        prefs = UserPreference(user_id=user.id)
        session.add(prefs)
    await session.flush()
    return profile, prefs


async def update_profile(
    session: AsyncSession, user: User, payload: ProfileUpdate
) -> ProfileOut:
    profile, _ = await ensure_children(session, user)
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(profile, field, value)
    await session.commit()
    await session.refresh(profile)
    return _profile_out(profile)


async def update_preferences(
    session: AsyncSession, user: User, payload: PreferencesUpdate
) -> PreferencesOut:
    _, prefs = await ensure_children(session, user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(prefs, field, value)
    await session.commit()
    await session.refresh(prefs)
    return _prefs_out(prefs)


async def list_allergies(session: AsyncSession, user: User) -> list[AllergyOut]:
    rows = await users_repo.list_allergies(session, user.id)
    return [AllergyOut.model_validate(row) for row in rows]


async def add_allergy(session: AsyncSession, user: User, payload: AllergyIn) -> AllergyOut:
    existing = (
        await session.execute(
            select(Allergy).where(
                Allergy.user_id == user.id, Allergy.ingredient_name == payload.ingredient_name
            )
        )
    ).scalar_one_or_none()
    if existing:
        raise ConflictError("That allergy is already on your profile")
    row = Allergy(user_id=user.id, **payload.model_dump())
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return AllergyOut.model_validate(row)


async def remove_allergy(session: AsyncSession, user: User, allergy_id: uuid.UUID) -> None:
    row = (
        await session.execute(
            select(Allergy).where(Allergy.id == allergy_id, Allergy.user_id == user.id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Allergy not found")
    await session.delete(row)
    await session.commit()


async def export_user_data(session: AsyncSession, user: User) -> dict:
    """Right-to-portability bundle: everything we hold that belongs to this user."""
    conversations = (
        await session.execute(select(Conversation).where(Conversation.user_id == user.id))
    ).scalars().all()
    messages: list[dict] = []
    for conversation in conversations:
        rows = (
            await session.execute(
                select(ChatMessage).where(ChatMessage.conversation_id == conversation.id)
            )
        ).scalars().all()
        messages.extend(
            {
                "conversation_id": str(row.conversation_id),
                "role": row.role,
                "content": row.content,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        )

    pantry = await kitchen_repo.pantry_items(session, user.id, include_consumed=True)
    plans = await kitchen_repo.plans_in_range(session, user.id, None, None)
    groceries = await kitchen_repo.grocery_lists(session, user.id)
    logs = (
        await session.execute(select(MealLog).where(MealLog.user_id == user.id))
    ).scalars().all()
    ratings = (
        await session.execute(select(RecipeRating).where(RecipeRating.user_id == user.id))
    ).scalars().all()
    saved = (
        await session.execute(select(SavedRecipe).where(SavedRecipe.user_id == user.id))
    ).scalars().all()
    history = (
        await session.execute(select(CookingHistory).where(CookingHistory.user_id == user.id))
    ).scalars().all()

    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "account": {"id": str(user.id), "email": user.email, "created_at": user.created_at.isoformat()},
        "profile": _profile_out(user.profile).model_dump(),
        "preferences": _prefs_out(user.preferences).model_dump(),
        "allergies": [AllergyOut.model_validate(a).model_dump(mode="json") for a in user.allergies],
        "conversations": [
            {"id": str(c.id), "title": c.title, "created_at": c.created_at.isoformat()}
            for c in conversations
        ],
        "messages": messages,
        "pantry": [
            {
                "name": item.name,
                "quantity": item.quantity,
                "unit": item.unit,
                "expiry_date": item.expiry_date.isoformat() if item.expiry_date else None,
            }
            for item in pantry
        ],
        "meal_plans": [
            {
                "id": str(plan.id),
                "name": plan.name,
                "start_date": plan.start_date.isoformat(),
                "end_date": plan.end_date.isoformat(),
                "items": [
                    {
                        "date": item.plan_date.isoformat(),
                        "meal_type": item.meal_type,
                        "recipe_id": str(item.recipe_id),
                        "servings": item.servings,
                        "completed": item.is_completed,
                    }
                    for item in plan.items
                ],
            }
            for plan in plans
        ],
        "grocery_lists": [
            {
                "name": row.name,
                "items": [
                    {"name": item.name, "quantity": item.quantity, "unit": item.unit}
                    for item in row.items
                ],
            }
            for row in groceries
        ],
        "meal_logs": [
            {
                "date": log.log_date.isoformat(),
                "meal_type": log.meal_type,
                "name": log.name,
                "nutrients": log.nutrients,
            }
            for log in logs
        ],
        "ratings": [
            {"recipe_id": str(row.recipe_id), "rating": row.rating} for row in ratings
        ],
        "saved_recipes": [{"recipe_id": str(row.recipe_id)} for row in saved],
        "cooking_history": [
            {
                "recipe_id": str(row.recipe_id),
                "completed_at": row.completed_at.isoformat(),
                "steps_completed": row.steps_completed,
            }
            for row in history
        ],
    }


async def delete_account(session: AsyncSession, user: User, password: str) -> None:
    if not verify_password(password, user.password_hash):
        raise InvalidCredentialsError("Password is incorrect")

    user.deleted_at = datetime.now(UTC)
    user.is_active = False
    user.token_version += 1
    # Personalisation events are interaction data, not part of the account: purge immediately.
    await session.execute(sa_delete(RecommendationEvent).where(RecommendationEvent.user_id == user.id))
    await users_repo.revoke_all_for_user(session, user.id)
    await session.commit()


async def purge_deleted_users(session: AsyncSession, older_than_days: int = 30) -> int:
    """Hard-delete accounts soft-deleted more than `older_than_days` ago (children cascade)."""
    cutoff = datetime.now(UTC) - timedelta(days=older_than_days)
    rows = (
        await session.execute(
            select(User).where(User.deleted_at.is_not(None), User.deleted_at < cutoff)
        )
    ).scalars().all()
    for user in rows:
        await session.delete(user)
    await session.commit()
    return len(rows)


def default_targets(user: User) -> dict[str, float]:
    """Targets from preferences, or a conservative well-known baseline. Never medical advice."""
    configured = (user.preferences.nutrition_targets if user.preferences else {}) or {}
    targets = {key: float(value) for key, value in configured.items() if isinstance(value, int | float)}
    return targets


def today_for(user: User) -> date:
    from zoneinfo import ZoneInfo

    tz = (user.profile.timezone if user.profile else "UTC") or "UTC"
    try:
        zone = ZoneInfo(tz)
    except Exception:
        zone = ZoneInfo("UTC")
    return datetime.now(zone).date()
