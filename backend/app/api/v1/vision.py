from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, UploadFile

from app.core.deps import CurrentUser, SessionDep, require_ai
from app.schemas.ops import ConfirmIngredientsRequest, VisionAnalysisOut
from app.services import vision as vision_service

router = APIRouter(prefix="/food-recognition", tags=["food recognition"])


@router.post(
    "/analyze",
    response_model=VisionAnalysisOut,
    dependencies=[Depends(require_ai)],
)
async def analyze(
    user: CurrentUser, session: SessionDep, file: UploadFile = File(...)
) -> VisionAnalysisOut:
    # The uploaded filename is never used for storage; see services/vision.py.
    return await vision_service.analyze_upload(session, user, file)


@router.post("/{upload_id}/confirm", response_model=VisionAnalysisOut)
async def confirm(
    upload_id: uuid.UUID,
    payload: ConfirmIngredientsRequest,
    user: CurrentUser,
    session: SessionDep,
) -> VisionAnalysisOut:
    return await vision_service.confirm(session, user, upload_id, payload)
