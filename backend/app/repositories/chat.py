"""Conversation queries."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.chat import ChatMessage, Conversation


async def list_conversations(
    session: AsyncSession, user_id: uuid.UUID, limit: int = 30
) -> list[Conversation]:
    rows = (
        await session.execute(
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .where(Conversation.user_id == user_id, Conversation.archived_at.is_(None))
            .order_by(func.coalesce(Conversation.last_message_at, Conversation.created_at).desc())
            .limit(limit)
        )
    ).scalars().unique().all()
    return list(rows)


async def get(session: AsyncSession, user_id: uuid.UUID, conversation_id: uuid.UUID) -> Conversation | None:
    return (
        (
            await session.execute(
                select(Conversation)
                .options(selectinload(Conversation.messages))
                .where(Conversation.id == conversation_id, Conversation.user_id == user_id)
            )
        )
        .scalars()
        .unique()
        .one_or_none()
    )


async def create(
    session: AsyncSession, user_id: uuid.UUID, title: str = "New conversation"
) -> Conversation:
    conversation = Conversation(user_id=user_id, title=title, last_message_at=datetime.now(UTC))
    session.add(conversation)
    await session.flush()
    return conversation


async def add_message(
    session: AsyncSession,
    conversation_id: uuid.UUID,
    *,
    role: str,
    content: str,
    tool_calls: list | None = None,
    citations: list | None = None,
    tokens: int = 0,
) -> ChatMessage:
    message = ChatMessage(
        conversation_id=conversation_id,
        role=role,
        content=content,
        tool_calls=tool_calls or [],
        citations=citations or [],
        tokens=tokens,
    )
    session.add(message)
    conversation = (
        await session.execute(select(Conversation).where(Conversation.id == conversation_id))
    ).scalar_one()
    conversation.last_message_at = datetime.now(UTC)
    await session.flush()
    return message


async def history_for_model(
    session: AsyncSession, conversation_id: uuid.UUID, limit: int = 20
) -> list[ChatMessage]:
    rows = (
        await session.execute(
            select(ChatMessage)
            .where(ChatMessage.conversation_id == conversation_id, ChatMessage.role != "tool")
            .order_by(ChatMessage.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return list(reversed(rows))


async def delete(session: AsyncSession, conversation: Conversation) -> None:
    await session.delete(conversation)
    await session.flush()
