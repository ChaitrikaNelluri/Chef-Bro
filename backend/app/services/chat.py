"""Chat service: conversation lifecycle, persistence and the streaming wrapper.

Streaming uses its own database session because the response outlives the request handler; the
assistant message is written when the stream finishes (or with whatever text was produced if the
client disconnects mid-stream).
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import AsyncIterator

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.chef.agent import answer, stream_answer
from app.ai.chef.prompts import FOLLOW_UPS, title_from_message
from app.ai.provider import ChatProvider
from app.core.config import settings
from app.core.db import SessionLocal
from app.core.errors import NotFoundError
from app.models.chat import ChatMessage, Conversation
from app.models.user import User
from app.repositories import chat as chat_repo
from app.repositories import users as users_repo
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationDetail,
    ConversationSummary,
    MessageOut,
    SaveRecipeFromChatRequest,
)
from app.services import recipes as recipes_service

logger = logging.getLogger("chefbro.chat")


def _message_out(row: ChatMessage) -> MessageOut:
    return MessageOut.model_validate(row)


def _summary(conversation: Conversation) -> ConversationSummary:
    preview = ""
    for row in conversation.messages:
        if row.role == "assistant" and row.content:
            preview = row.content[:140]
            break
    if not preview:
        for row in conversation.messages:
            if row.role == "user" and row.content:
                preview = row.content[:140]
                break
    return ConversationSummary(
        id=conversation.id,
        title=conversation.title,
        last_message_at=conversation.last_message_at,
        message_count=len(conversation.messages),
        preview=preview,
    )


async def list_conversations(session: AsyncSession, user: User, limit: int = 30) -> list[ConversationSummary]:
    rows = await chat_repo.list_conversations(session, user.id, limit=limit)
    return [_summary(row) for row in rows]


async def get_conversation(
    session: AsyncSession, user: User, conversation_id: uuid.UUID
) -> ConversationDetail:
    conversation = await chat_repo.get(session, user.id, conversation_id)
    if conversation is None:
        raise NotFoundError("Conversation not found")
    return ConversationDetail(
        id=conversation.id,
        title=conversation.title,
        created_at=conversation.created_at,
        messages=[_message_out(row) for row in conversation.messages],
    )


async def _prepare(
    session: AsyncSession, user: User, payload: ChatRequest
) -> tuple[Conversation, list[ChatMessage]]:
    if payload.conversation_id:
        conversation = await chat_repo.get(session, user.id, payload.conversation_id)
        if conversation is None:
            raise NotFoundError("Conversation not found")
    else:
        conversation = await chat_repo.create(session, user.id, title_from_message(payload.message))
    history = await chat_repo.history_for_model(session, conversation.id)
    await chat_repo.add_message(session, conversation.id, role="user", content=payload.message)
    await session.commit()
    return conversation, history


async def send_message(
    session: AsyncSession,
    user: User,
    payload: ChatRequest,
    *,
    provider: ChatProvider | None = None,
) -> ChatResponse:
    conversation, history = await _prepare(session, user, payload)
    outcome = await answer(
        session, user, history, payload.message, use_pantry=payload.use_pantry, provider=provider
    )
    row = await chat_repo.add_message(
        session,
        conversation.id,
        role="assistant",
        content=outcome.text,
        tool_calls=outcome.tool_calls,
        citations=outcome.citations,
        tokens=outcome.tokens,
    )
    await session.commit()
    await session.refresh(row)
    return ChatResponse(
        conversation_id=conversation.id,
        message=_message_out(row),
        suggested_followups=FOLLOW_UPS[:2],
    )


async def stream_message(
    user_id: uuid.UUID,
    payload: ChatRequest,
    *,
    provider: ChatProvider | None = None,
) -> AsyncIterator[dict]:
    """Yield agent events; persists the assistant message at the end."""
    async with SessionLocal() as session:
        user = await users_repo.by_id(session, user_id)
        if user is None:
            yield {"event": "error", "code": "unauthorized", "message": "Session is no longer valid"}
            return
        conversation, history = await _prepare(session, user, payload)
        yield {
            "event": "start",
            "conversation_id": str(conversation.id),
            "title": conversation.title,
        }
        collected_parts: list[str] = []
        final: dict = {}
        try:
            async for event in stream_answer(
                session, user, history, payload.message, use_pantry=payload.use_pantry, provider=provider
            ):
                if event["event"] == "done":
                    final = event
                    collected_parts.append(event["text"])
                else:
                    yield event
        except Exception as exc:  # provider/network failure mid-stream
            logger.exception("chat_stream_failed user=%s", user_id)
            from app.core.errors import AppError

            message = (
                exc.message
                if isinstance(exc, AppError)
                else "The chef could not finish that answer. Please try again."
            )
            row = await chat_repo.add_message(
                session,
                conversation.id,
                role="assistant",
                content="".join(collected_parts) or message,
                citations=[],
            )
            await session.commit()
            yield {"event": "error", "code": "ai_error", "message": message}
            return

        text = final.get("text") or "".join(collected_parts)
        row = await chat_repo.add_message(
            session,
            conversation.id,
            role="assistant",
            content=text,
            tool_calls=final.get("tool_calls", []),
            citations=final.get("citations", []),
            tokens=int(final.get("tokens") or 0),
        )
        await session.commit()
        await session.refresh(row)
        yield {
            "event": "done",
            "conversation_id": str(conversation.id),
            "message_id": str(row.id),
            "message": _message_out(row).model_dump(mode="json"),
            "suggested_followups": FOLLOW_UPS[:2],
        }


async def rename_conversation(
    session: AsyncSession, user: User, conversation_id: uuid.UUID, title: str, archived: bool | None
) -> ConversationSummary:
    conversation = await chat_repo.get(session, user.id, conversation_id)
    if conversation is None:
        raise NotFoundError("Conversation not found")
    conversation.title = title[:140]
    if archived is not None:
        from datetime import UTC, datetime

        conversation.archived_at = datetime.now(UTC) if archived else None
    await session.commit()
    refreshed = await chat_repo.get(session, user.id, conversation_id)
    assert refreshed is not None
    return _summary(refreshed)


async def delete_conversation(session: AsyncSession, user: User, conversation_id: uuid.UUID) -> None:
    conversation = await chat_repo.get(session, user.id, conversation_id)
    if conversation is None:
        raise NotFoundError("Conversation not found")
    await chat_repo.delete(session, conversation)
    await session.commit()


def suggestions(user: User) -> list[str]:
    name = user.profile.display_name if user.profile else "there"
    return [
        f"Hi {name}! What can I cook with eggs, tomatoes and rice?",
        "How do I fix a curry that turned out too salty?",
        "Give me a high-protein dinner under 30 minutes.",
        "How should I store cooked chicken safely?",
    ]


async def save_recipe_from_chat(
    session: AsyncSession, user: User, payload: SaveRecipeFromChatRequest
):
    return await recipes_service.persist_recipe_from_chat(
        session,
        user,
        name=payload.name,
        description=payload.description,
        cuisine=payload.cuisine,
        servings=payload.servings,
        ingredients=payload.ingredients,
        steps=payload.steps,
    )


async def conversation_owner(session: AsyncSession, conversation_id: uuid.UUID) -> uuid.UUID | None:
    row = (
        await session.execute(select(Conversation.user_id).where(Conversation.id == conversation_id))
    ).scalar_one_or_none()
    return row


def ai_available() -> bool:
    return settings.ai_enabled
