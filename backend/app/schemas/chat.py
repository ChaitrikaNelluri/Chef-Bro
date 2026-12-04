from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: uuid.UUID | None = None
    use_pantry: bool = False


class Citation(BaseModel):
    chunk_id: str
    document: str
    section: str
    source: str


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    content: str
    citations: list[Citation] = Field(default_factory=list)
    tool_calls: list[dict] = Field(default_factory=list)
    tokens: int = 0
    created_at: datetime


class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    message: MessageOut
    suggested_followups: list[str] = Field(default_factory=list)


class ConversationSummary(BaseModel):
    id: uuid.UUID
    title: str
    last_message_at: datetime | None
    message_count: int
    preview: str


class ConversationListResponse(BaseModel):
    items: list[ConversationSummary]


class ConversationDetail(BaseModel):
    id: uuid.UUID
    title: str
    created_at: datetime
    messages: list[MessageOut]


class RenameConversationRequest(BaseModel):
    title: str = Field(min_length=1, max_length=140)
    archived: bool | None = None


class SuggestionsResponse(BaseModel):
    suggestions: list[str]


class SaveRecipeFromChatRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=2000)
    cuisine: str = Field(default="global", max_length=60)
    servings: int = Field(default=2, ge=1, le=12)
    ingredients: list[str] = Field(min_length=1, max_length=40)
    steps: list[str] = Field(min_length=1, max_length=40)
