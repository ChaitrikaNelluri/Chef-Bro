from __future__ import annotations

import json
import uuid

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse

from app.core.deps import CurrentUser, SessionDep, require_ai
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationDetail,
    ConversationListResponse,
    RenameConversationRequest,
    SaveRecipeFromChatRequest,
    SuggestionsResponse,
)
from app.schemas.recipes import RecipeDetail
from app.services import chat as chat_service

router = APIRouter(prefix="/chat", tags=["chef chat"])


@router.post("/stream", dependencies=[Depends(require_ai)])
async def stream_chat(payload: ChatRequest, user: CurrentUser) -> StreamingResponse:
    """Server-Sent Events. Frames: start, citations, token, tool, done, error."""

    async def event_source():
        try:
            async for event in chat_service.stream_message(user.id, payload):
                yield f"event: {event['event']}\ndata: {json.dumps(event, default=str)}\n\n"
        except Exception:  # pragma: no cover - defensive: never leave the client hanging silently
            payload_error = {
                "event": "error",
                "code": "internal_error",
                "message": "The chef hit an unexpected problem. Please try again.",
            }
            yield f"event: error\ndata: {json.dumps(payload_error)}\n\n"

    return StreamingResponse(
        event_source(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/messages", response_model=ChatResponse, dependencies=[Depends(require_ai)])
async def send_message(
    payload: ChatRequest, user: CurrentUser, session: SessionDep
) -> ChatResponse:
    return await chat_service.send_message(session, user, payload)


@router.get("/conversations", response_model=ConversationListResponse)
async def list_conversations(
    user: CurrentUser, session: SessionDep, limit: int = Query(default=30, ge=1, le=100)
) -> ConversationListResponse:
    items = await chat_service.list_conversations(session, user, limit=limit)
    return ConversationListResponse(items=items)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: uuid.UUID, user: CurrentUser, session: SessionDep
) -> ConversationDetail:
    return await chat_service.get_conversation(session, user, conversation_id)


@router.patch("/conversations/{conversation_id}")
async def rename_conversation(
    conversation_id: uuid.UUID,
    payload: RenameConversationRequest,
    user: CurrentUser,
    session: SessionDep,
) -> dict:
    summary = await chat_service.rename_conversation(
        session, user, conversation_id, payload.title, payload.archived
    )
    return summary.model_dump(mode="json")


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
)
async def delete_conversation(
    conversation_id: uuid.UUID, user: CurrentUser, session: SessionDep
) -> None:
    await chat_service.delete_conversation(session, user, conversation_id)


@router.post(
    "/conversations/{conversation_id}/save-recipe",
    response_model=RecipeDetail,
    status_code=status.HTTP_201_CREATED,
)
async def save_recipe_from_chat(
    conversation_id: uuid.UUID,
    payload: SaveRecipeFromChatRequest,
    user: CurrentUser,
    session: SessionDep,
) -> RecipeDetail:
    # Ownership check: the conversation must belong to the caller.
    await chat_service.get_conversation(session, user, conversation_id)
    return await chat_service.save_recipe_from_chat(session, user, payload)


@router.get("/suggestions", response_model=SuggestionsResponse)
async def suggestions(user: CurrentUser) -> SuggestionsResponse:
    return SuggestionsResponse(suggestions=chat_service.suggestions(user))
