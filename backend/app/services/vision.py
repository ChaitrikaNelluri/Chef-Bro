"""Food-image recognition workflow.

Uploads are validated by magic bytes (not the client's content type), size-capped, stored under a
server-generated key, and analysed by the vision adapter. Candidates are always presented as
candidates with confidence plus explicit uncertainties; confirming them is what turns them into
recipe suggestions.
"""

from __future__ import annotations

import base64
import logging
import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.provider import ChatProvider
from app.ai.vision.analyzer import analyze_image
from app.core.config import settings
from app.core.errors import NotFoundError, ValidationAppError
from app.models.ops import ImageUpload
from app.models.user import User
from app.schemas.ops import (
    ConfirmIngredientsRequest,
    IngredientCandidate,
    VisionAnalysisOut,
)
from app.schemas.recipes import IngredientSearchRequest
from app.services import recipes as recipes_service

logger = logging.getLogger("chefbro.vision")

MAGIC = {
    "image/jpeg": (b"\xff\xd8\xff", "jpg"),
    "image/png": (b"\x89PNG\r\n\x1a\n", "png"),
    "image/webp": (b"RIFF", "webp"),
}

DISCLAIMER = (
    "Identification is best-effort from the photo. Quantities, hidden ingredients, spices and "
    "allergens cannot be determined — please confirm the items before relying on them."
)


def sniff_mime(header: bytes) -> str | None:
    for mime, (magic, _) in MAGIC.items():
        if header.startswith(magic):
            if mime == "image/webp" and header[8:12] != b"WEBP":
                continue
            return mime
    return None


async def _read_validated(upload: UploadFile) -> tuple[bytes, str, str]:
    data = await upload.read()
    if not data:
        raise ValidationAppError("The uploaded file is empty")
    if len(data) > settings.max_upload_bytes:
        raise ValidationAppError(
            f"Image is too large. Maximum size is {settings.max_upload_bytes // (1024 * 1024)} MB."
        )
    mime = sniff_mime(data[:16])
    if mime is None:
        raise ValidationAppError("Only JPEG, PNG or WebP images are supported")
    return data, mime, MAGIC[mime][1]


def _storage_path(user_id: uuid.UUID, extension: str) -> tuple[Path, str]:
    key = f"{user_id}/{uuid.uuid4().hex}.{extension}"
    path = settings.upload_path / key
    path.parent.mkdir(parents=True, exist_ok=True)
    return path, key


async def _suggest(session: AsyncSession, user: User, names: list[str], limit: int = 6):
    if not names:
        return []
    result = await recipes_service.search_by_ingredients(
        session, user, IngredientSearchRequest(ingredients=names, limit=limit, include_pantry=False)
    )
    return [item.recipe for item in result.items]


async def analyze_upload(
    session: AsyncSession,
    user: User,
    upload: UploadFile,
    *,
    provider: ChatProvider | None = None,
) -> VisionAnalysisOut:
    data, mime, extension = await _read_validated(upload)
    path, key = _storage_path(user.id, extension)
    path.write_bytes(data)

    data_uri = f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"
    analysis = await analyze_image(data_uri, provider=provider)

    row = ImageUpload(
        user_id=user.id,
        storage_key=key,
        mime_type=mime,
        size_bytes=len(data),
        kind="ingredients",
        analysis=analysis,
        model=analysis.get("model"),
    )
    session.add(row)
    await session.flush()

    confident = [item["name"] for item in analysis["candidates"] if item["confidence"] >= 0.5]
    recipes = await _suggest(session, user, confident)
    await session.commit()

    return VisionAnalysisOut(
        upload_id=row.id,
        candidates=[IngredientCandidate(**item) for item in analysis["candidates"]],
        uncertainties=analysis["uncertainties"],
        suggested_recipes=recipes,
        disclaimer=DISCLAIMER,
    )


async def confirm(
    session: AsyncSession, user: User, upload_id: uuid.UUID, payload: ConfirmIngredientsRequest
) -> VisionAnalysisOut:
    row = (
        await session.execute(
            select(ImageUpload).where(ImageUpload.id == upload_id, ImageUpload.user_id == user.id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Upload not found")

    candidates = {item["name"] for item in (row.analysis or {}).get("candidates", [])}
    confirmed = [name.strip().lower() for name in payload.confirmed if name.strip()]
    unknown = [name for name in confirmed if candidates and name not in candidates]
    if unknown:
        # User-corrected items are allowed, but recorded separately so the research harness can
        # measure correction rate rather than silently trusting them.
        logger.info("vision_user_added_items upload=%s count=%s", upload_id, len(unknown))

    row.confirmed_items = confirmed
    recipes = await _suggest(session, user, confirmed)
    await session.commit()

    return VisionAnalysisOut(
        upload_id=row.id,
        candidates=[IngredientCandidate(**item) for item in (row.analysis or {}).get("candidates", [])],
        uncertainties=list((row.analysis or {}).get("uncertainties", [])),
        suggested_recipes=recipes,
        disclaimer=DISCLAIMER,
    )
