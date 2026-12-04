"""The chef agent.

Flow for one turn:
1. Retrieve culinary reference chunks for the question (RAG).
2. Build the message array: system rules + user context + retrieved sources + history + question.
3. Stream the completion. If the model asks for tools, run them, append results and continue —
   bounded by `AI_MAX_TOOL_ROUNDS` so a loop cannot run away.
4. Emit events; the caller persists the final assistant message.

Events are plain dicts so the API layer can map them to SSE frames without knowing the internals.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.chef import prompts
from app.ai.chef.tools import TOOL_SPECS, ToolContext, execute, pantry_names
from app.ai.provider import ChatProvider, Message, ToolCall, build_provider
from app.ai.rag.retriever import retrieve
from app.core.config import settings
from app.models.chat import ChatMessage
from app.models.user import User

logger = logging.getLogger("chefbro.agent")


@dataclass
class AgentOutcome:
    text: str = ""
    tool_calls: list[dict] = field(default_factory=list)
    citations: list[dict] = field(default_factory=list)
    tokens: int = 0


def _history(messages: Sequence[ChatMessage]) -> list[Message]:
    converted: list[Message] = []
    for row in messages[-12:]:
        if row.role not in {"user", "assistant"} or not row.content:
            continue
        converted.append(Message(role=row.role, content=row.content))
    return converted


async def _build_messages(
    session: AsyncSession, user: User, history: Sequence[ChatMessage], question: str, use_pantry: bool
) -> tuple[list[Message], list[dict]]:
    retrieved = await retrieve(session, question, k=3)
    context_block = prompts.retrieval_context(retrieved)
    pantry: list[str] = []
    if use_pantry:
        pantry = await pantry_names(ToolContext(session=session, user=user))
    system = prompts.SYSTEM_PROMPT + "\n\n" + prompts.user_context(
        user, pantry=pantry, use_pantry=use_pantry
    )
    if context_block:
        system += "\n\n" + context_block
    messages = [Message(role="system", content=system)]
    messages.extend(_history(history))
    messages.append(Message(role="user", content=question))
    return messages, [item.citation() | {"score": item.score} for item in retrieved]


async def stream_answer(
    session: AsyncSession,
    user: User,
    history: Sequence[ChatMessage],
    question: str,
    *,
    use_pantry: bool = False,
    provider: ChatProvider | None = None,
) -> AsyncIterator[dict]:
    provider = provider or build_provider()
    messages, citations = await _build_messages(session, user, history, question, use_pantry)
    if citations:
        yield {"event": "citations", "citations": citations}

    log: list[dict] = []
    outcome_text = ""
    prompt_tokens = 0
    completion_tokens = 0

    for round_index in range(settings.ai_max_tool_rounds + 1):
        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []
        async for event in provider.stream(messages, TOOL_SPECS):
            if event["type"] == "text":
                text_parts.append(event["text"])
                yield {"event": "token", "text": event["text"]}
            elif event["type"] == "tool_calls":
                tool_calls = event["tool_calls"]
            elif event["type"] == "usage":
                prompt_tokens += int(event.get("prompt_tokens") or 0)
                completion_tokens += int(event.get("completion_tokens") or 0)

        round_text = "".join(text_parts)
        outcome_text += round_text

        if not tool_calls:
            break

        messages.append(Message(role="assistant", content=round_text, tool_calls=tool_calls))
        ctx = ToolContext(session=session, user=user)
        for call in tool_calls:
            payload, status = await execute(ctx, call.name, call.json_arguments())
            log.append({"name": call.name, "status": status})
            yield {"event": "tool", "name": call.name, "status": status}
            messages.append(
                Message(role="tool", tool_call_id=call.id, name=call.name, content=_compact(payload))
            )

        if round_index >= settings.ai_max_tool_rounds:
            note = (
                "\n\nI stopped here because the request needed more steps than I can take at once. "
                "Could you narrow it down a little?"
            )
            outcome_text += note
            yield {"event": "token", "text": note}
            break

    if not outcome_text.strip():
        fallback = (
            "I couldn't put an answer together just now. Could you rephrase the question, or tell me "
            "what ingredients you have?"
        )
        outcome_text = fallback
        yield {"event": "token", "text": fallback}

    yield {
        "event": "done",
        "text": outcome_text,
        "tool_calls": log,
        "citations": citations,
        "tokens": prompt_tokens + completion_tokens,
    }


async def answer(
    session: AsyncSession,
    user: User,
    history: Sequence[ChatMessage],
    question: str,
    *,
    use_pantry: bool = False,
    provider: ChatProvider | None = None,
) -> AgentOutcome:
    outcome = AgentOutcome()
    async for event in stream_answer(
        session, user, history, question, use_pantry=use_pantry, provider=provider
    ):
        if event["event"] == "done":
            outcome.text = event["text"]
            outcome.tool_calls = event["tool_calls"]
            outcome.citations = event["citations"]
            outcome.tokens = event["tokens"]
    return outcome


def _compact(payload: dict) -> str:
    """Tool output must stay small: it costs tokens and long JSON confuses smaller models."""
    import json

    text = json.dumps(payload, default=str)
    if len(text) <= 4000:
        return text
    # Never emit invalid JSON: wrap the preview instead of slicing the document.
    return json.dumps({"truncated": True, "preview": text[:3900]})
