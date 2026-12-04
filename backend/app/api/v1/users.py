from __future__ import annotations

import uuid

from fastapi import APIRouter, status

from app.core.deps import CurrentUser, SessionDep
from app.repositories import users as users_repo
from app.schemas.users import (
    AccountDeleteRequest,
    AllergyIn,
    AllergyOut,
    ExportResponse,
    MeOut,
    MeUpdate,
    PreferencesOut,
    PreferencesUpdate,
    ProfileOut,
    ProfileUpdate,
)
from app.services import users as users_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=MeOut)
async def get_me(user: CurrentUser, session: SessionDep) -> MeOut:
    await users_service.ensure_children(session, user)
    await session.commit()
    refreshed = await users_repo.by_id(session, user.id)
    return users_service.me_out(refreshed or user)


@router.put("/me", response_model=MeOut)
async def update_me(payload: MeUpdate, user: CurrentUser, session: SessionDep) -> MeOut:
    if payload.profile:
        await users_service.update_profile(session, user, payload.profile)
    if payload.preferences:
        await users_service.update_preferences(session, user, payload.preferences)
    refreshed = await users_repo.by_id(session, user.id)
    assert refreshed is not None
    return users_service.me_out(refreshed)


@router.put("/me/profile", response_model=ProfileOut)
async def update_profile(
    payload: ProfileUpdate, user: CurrentUser, session: SessionDep
) -> ProfileOut:
    return await users_service.update_profile(session, user, payload)


@router.get("/preferences", response_model=PreferencesOut)
async def get_preferences(user: CurrentUser, session: SessionDep) -> PreferencesOut:
    _, prefs = await users_service.ensure_children(session, user)
    await session.commit()
    return PreferencesOut.model_validate(prefs)


@router.put("/preferences", response_model=PreferencesOut)
async def update_preferences(
    payload: PreferencesUpdate, user: CurrentUser, session: SessionDep
) -> PreferencesOut:
    return await users_service.update_preferences(session, user, payload)


@router.get("/me/allergies", response_model=list[AllergyOut])
async def list_allergies(user: CurrentUser, session: SessionDep) -> list[AllergyOut]:
    return await users_service.list_allergies(session, user)


@router.post("/me/allergies", response_model=AllergyOut, status_code=status.HTTP_201_CREATED)
async def add_allergy(payload: AllergyIn, user: CurrentUser, session: SessionDep) -> AllergyOut:
    return await users_service.add_allergy(session, user, payload)


@router.delete("/me/allergies/{allergy_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def remove_allergy(
    allergy_id: uuid.UUID, user: CurrentUser, session: SessionDep
) -> None:
    await users_service.remove_allergy(session, user, allergy_id)


@router.get("/me/export", response_model=ExportResponse)
async def export_data(user: CurrentUser, session: SessionDep) -> ExportResponse:
    return ExportResponse(export=await users_service.export_user_data(session, user))


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def delete_account(
    payload: AccountDeleteRequest, user: CurrentUser, session: SessionDep
) -> None:
    await users_service.delete_account(session, user, payload.password)
