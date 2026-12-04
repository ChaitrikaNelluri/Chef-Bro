"""Interactive cooking sessions.

A session is a persisted pointer (recipe, servings, current step, completed steps) plus derived
payload (steps with timers, ingredient checklist). Questions asked mid-cook are answered with the
chef grounded in the recipe and the culinary knowledge base — the session never leaves the page.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.chef import prompts
from app.ai.provider import Message, build_provider
from app.ai.rag.retriever import retrieve
from app.core.errors import NotFoundError
from app.models.ops import CookingHistory, CookingSession
from app.models.user import User
from app.repositories import recipes as recipes_repo
from app.schemas.ops import (
    CompleteCookingResponse,
    CookingAnswer,
    CookingSessionOut,
    CookingSessionUpdate,
    CookingStepOut,
)
from app.services import recipes as recipes_service


def _steps(recipe, servings: int) -> list[CookingStepOut]:
    steps: list[CookingStepOut] = []
    for index, step in enumerate(recipe.steps or []):
        if not isinstance(step, dict) or not step.get("text"):
            continue
        steps.append(
            CookingStepOut(
                index=index,
                text=str(step["text"]),
                duration_seconds=step.get("duration_seconds"),
                tip=step.get("tip"),
                ingredients=[],
            )
        )
    # Attach ingredients mentioned by name so the UI can show a per-step checklist.
    for item in steps:
        lowered = item.text.lower()
        item.ingredients = [
            f"{ingredient.quantity:g} {ingredient.unit} {ingredient.name}"
            for ingredient in recipe.ingredients
            if ingredient.name.lower() in lowered
        ][:6]
    return steps


async def _payload(session: AsyncSession, user: User, row: CookingSession) -> CookingSessionOut:
    recipe = await recipes_repo.get(session, row.recipe_id)
    if recipe is None or not recipes_service.is_allowed(user, recipe):
        raise NotFoundError("Recipe not found")
    steps = _steps(recipe, row.servings)
    checklist = [
        {
            "ingredient": ingredient.name,
            "quantity": round(ingredient.quantity * (row.servings / max(1, recipe.servings)), 2),
            "unit": ingredient.unit,
            "optional": ingredient.optional,
        }
        for ingredient in recipe.ingredients
    ]
    return CookingSessionOut(
        id=row.id,
        recipe_id=recipe.id,
        recipe_name=recipe.name,
        servings=row.servings,
        current_step=row.current_step,
        completed_steps=list(row.completed_steps or []),
        status=row.status,
        steps=steps,
        checklist=checklist,
        total_steps=len(steps),
    )


async def start(
    session: AsyncSession, user: User, recipe_id: uuid.UUID, servings: int
) -> CookingSessionOut:
    recipe = await recipes_repo.get(session, recipe_id)
    if recipe is None or not recipes_service.is_allowed(user, recipe):
        raise NotFoundError("Recipe not found")
    row = CookingSession(
        user_id=user.id,
        recipe_id=recipe_id,
        servings=max(1, servings),
        current_step=0,
        completed_steps=[],
        status="active",
        started_at=datetime.now(UTC),
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return await _payload(session, user, row)


async def get(session: AsyncSession, user: User, session_id: uuid.UUID) -> CookingSessionOut:
    row = (
        await session.execute(
            select(CookingSession).where(
                CookingSession.id == session_id, CookingSession.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Cooking session not found")
    return await _payload(session, user, row)


async def update(
    session: AsyncSession, user: User, session_id: uuid.UUID, payload: CookingSessionUpdate
) -> CookingSessionOut:
    row = (
        await session.execute(
            select(CookingSession).where(
                CookingSession.id == session_id, CookingSession.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Cooking session not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        if field == "completed_steps" and value is not None:
            row.completed_steps = sorted({int(step) for step in value if isinstance(step, int)})
        else:
            setattr(row, field, value)
    await session.commit()
    await session.refresh(row)
    return await _payload(session, user, row)


async def ask(
    session: AsyncSession, user: User, session_id: uuid.UUID, question: str
) -> CookingAnswer:
    row = (
        await session.execute(
            select(CookingSession).where(
                CookingSession.id == session_id, CookingSession.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Cooking session not found")
    recipe = await recipes_repo.get(session, row.recipe_id)
    if recipe is None:
        raise NotFoundError("Recipe not found")

    provider = build_provider()
    retrieved = await retrieve(session, question, k=3)
    context = prompts.retrieval_context(retrieved)
    current = _steps(recipe, row.servings)
    step_text = current[row.current_step].text if 0 <= row.current_step < len(current) else ""

    messages = [
        Message(
            role="system",
            content=(
                prompts.SYSTEM_PROMPT
                + "\n\n"
                + prompts.user_context(user)
                + f"\n\nCOOKING SESSION (data): recipe '{recipe.name}', servings {row.servings}, "
                f"current step: {step_text!r}."
                + ("\n\n" + context if context else "")
                + "\n\nAnswer in at most 120 words, focused on the current step."
            ),
        ),
        Message(role="user", content=question),
    ]
    completion = await provider.complete(messages)
    return CookingAnswer(
        answer=completion.content.strip(),
        citations=[item.citation() for item in retrieved],
    )


async def complete(
    session: AsyncSession, user: User, session_id: uuid.UUID
) -> CompleteCookingResponse:
    row = (
        await session.execute(
            select(CookingSession).where(
                CookingSession.id == session_id, CookingSession.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Cooking session not found")
    now = datetime.now(UTC)
    duration = int((now - row.started_at).total_seconds()) if row.started_at else None
    row.status = "completed"
    row.finished_at = now
    history = CookingHistory(
        user_id=user.id,
        recipe_id=row.recipe_id,
        steps_completed=len(row.completed_steps or []),
        duration_seconds=duration,
        completed_at=now,
    )
    session.add(history)
    await session.commit()
    await session.refresh(history)
    return CompleteCookingResponse(ok=True, history_id=history.id, duration_seconds=duration)
