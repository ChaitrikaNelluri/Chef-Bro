from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status

from app.core.deps import CurrentUser, SessionDep, require_ai
from app.schemas.ops import (
    CompleteCookingResponse,
    CookingAnswer,
    CookingQuestion,
    CookingSessionCreate,
    CookingSessionOut,
    CookingSessionUpdate,
)
from app.services import cooking as cooking_service

router = APIRouter(prefix="/cooking", tags=["cooking mode"])


@router.post("/sessions", response_model=CookingSessionOut, status_code=status.HTTP_201_CREATED)
async def start_session(
    payload: CookingSessionCreate, user: CurrentUser, session: SessionDep
) -> CookingSessionOut:
    return await cooking_service.start(session, user, payload.recipe_id, payload.servings)


@router.get("/sessions/{session_id}", response_model=CookingSessionOut)
async def get_session(
    session_id: uuid.UUID, user: CurrentUser, session: SessionDep
) -> CookingSessionOut:
    return await cooking_service.get(session, user, session_id)


@router.patch("/sessions/{session_id}", response_model=CookingSessionOut)
async def update_session(
    session_id: uuid.UUID,
    payload: CookingSessionUpdate,
    user: CurrentUser,
    session: SessionDep,
) -> CookingSessionOut:
    return await cooking_service.update(session, user, session_id, payload)


@router.post(
    "/sessions/{session_id}/ask",
    response_model=CookingAnswer,
    dependencies=[Depends(require_ai)],
)
async def ask_chef(
    session_id: uuid.UUID, payload: CookingQuestion, user: CurrentUser, session: SessionDep
) -> CookingAnswer:
    return await cooking_service.ask(session, user, session_id, payload.question)


@router.post("/sessions/{session_id}/complete", response_model=CompleteCookingResponse)
async def complete_session(
    session_id: uuid.UUID, user: CurrentUser, session: SessionDep
) -> CompleteCookingResponse:
    return await cooking_service.complete(session, user, session_id)
