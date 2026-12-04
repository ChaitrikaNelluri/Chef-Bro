"""LLM and embedding providers.

One OpenAI-compatible client serves both OpenAI and Gemini (Gemini publishes an
OpenAI-compatible surface), so provider switching is configuration, not a second SDK. Missing
credentials raise `AIConfigurationError` — the API surfaces that as a 503 and never fabricates
an answer.

Embeddings have a deterministic offline implementation (`local`) used by tests and by the
no-key developer experience. It produces real, stable vectors from hashed token buckets; it is
much weaker than a trained embedding model and is labelled as such everywhere it is used.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import AsyncIterator, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

import httpx

from app.core.config import settings
from app.core.errors import AIConfigurationError, AIProviderError

Role = Literal["system", "user", "assistant", "tool"]


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str

    def json_arguments(self) -> dict:
        try:
            value = json.loads(self.arguments or "{}")
            return value if isinstance(value, dict) else {}
        except json.JSONDecodeError:
            return {}


@dataclass
class Message:
    role: Role
    content: str = ""
    name: str | None = None
    tool_call_id: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    images: list[str] = field(default_factory=list)  # data URIs

    def to_api(self) -> dict:
        payload: dict[str, Any] = {"role": self.role}
        if self.role == "tool":
            payload["content"] = self.content
            payload["tool_call_id"] = self.tool_call_id
            return payload
        if self.images:
            payload["content"] = [
                {"type": "text", "text": self.content or ""},
                *[
                    {"type": "image_url", "image_url": {"url": uri}}
                    for uri in self.images
                ],
            ]
        else:
            payload["content"] = self.content
        if self.tool_calls:
            payload["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {"name": call.name, "arguments": call.arguments},
                }
                for call in self.tool_calls
            ]
        if self.name:
            payload["name"] = self.name
        return payload


@dataclass
class Completion:
    content: str
    tool_calls: list[ToolCall]
    prompt_tokens: int = 0
    completion_tokens: int = 0
    finish_reason: str | None = None

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict

    def to_api(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


class ChatProvider(Protocol):
    model: str

    async def complete(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec] | None = None
    ) -> Completion: ...

    def stream(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec] | None = None
    ) -> AsyncIterator[dict]: ...

    async def complete_json(self, messages: Sequence[Message]) -> dict: ...


class OpenAICompatibleProvider:
    """httpx client for any OpenAI-compatible chat-completions endpoint."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float | None = None,
        temperature: float | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout or settings.ai_request_timeout_seconds
        self.temperature = temperature if temperature is not None else settings.ai_temperature

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _payload(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec] | None, stream: bool
    ) -> dict:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [message.to_api() for message in messages],
            "temperature": self.temperature,
            "stream": stream,
        }
        if tools:
            payload["tools"] = [tool.to_api() for tool in tools]
            payload["tool_choice"] = "auto"
        if stream:
            payload["stream_options"] = {"include_usage": True}
        return payload

    async def complete(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec] | None = None
    ) -> Completion:
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json=self._payload(messages, tools, stream=False),
                )
        except httpx.HTTPError as exc:
            raise AIProviderError(f"Could not reach the AI provider: {exc.__class__.__name__}") from exc

        if response.status_code >= 400:
            raise AIProviderError(
                "AI provider rejected the request",
                details={"status": response.status_code, "provider_message": _safe_error(response)},
            )

        data = response.json()
        choices = data.get("choices") or []
        if not choices:
            raise AIProviderError("AI provider returned no choices")
        message = choices[0].get("message") or {}
        tool_calls = [
            ToolCall(
                id=call.get("id") or f"call_{index}",
                name=(call.get("function") or {}).get("name", ""),
                arguments=(call.get("function") or {}).get("arguments", "{}"),
            )
            for index, call in enumerate(message.get("tool_calls") or [])
        ]
        usage = data.get("usage") or {}
        return Completion(
            content=message.get("content") or "",
            tool_calls=tool_calls,
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
            finish_reason=choices[0].get("finish_reason"),
        )

    async def stream(  # type: ignore[override]
        self, messages: Sequence[Message], tools: Sequence[ToolSpec] | None = None
    ) -> AsyncIterator[dict]:
        """Yield {"type": "text"|"tool_calls"|"usage", ...} events."""
        buffer: dict[int, dict[str, str]] = {}
        usage: dict[str, int] = {}
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                async with client.stream(
                    "POST",
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json=self._payload(messages, tools, stream=True),
                ) as response:
                    if response.status_code >= 400:
                        body = await response.aread()
                        raise AIProviderError(
                            "AI provider rejected the stream",
                            details={
                                "status": response.status_code,
                                "provider_message": body.decode("utf-8", "ignore")[:300],
                            },
                        )
                    async for line in response.aiter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        chunk = line[5:].strip()
                        if chunk == "[DONE]":
                            break
                        try:
                            payload = json.loads(chunk)
                        except json.JSONDecodeError:
                            continue
                        if payload.get("usage"):
                            usage = {
                                "prompt_tokens": int(payload["usage"].get("prompt_tokens") or 0),
                                "completion_tokens": int(
                                    payload["usage"].get("completion_tokens") or 0
                                ),
                            }
                        for choice in payload.get("choices") or []:
                            delta = choice.get("delta") or {}
                            if delta.get("content"):
                                yield {"type": "text", "text": delta["content"]}
                            for call in delta.get("tool_calls") or []:
                                index = int(call.get("index", 0))
                                slot = buffer.setdefault(index, {"id": "", "name": "", "arguments": ""})
                                if call.get("id"):
                                    slot["id"] = call["id"]
                                function = call.get("function") or {}
                                if function.get("name"):
                                    slot["name"] = function["name"]
                                if function.get("arguments"):
                                    slot["arguments"] += function["arguments"]
        except httpx.HTTPError as exc:
            raise AIProviderError(f"AI stream failed: {exc.__class__.__name__}") from exc

        if buffer:
            calls = [
                ToolCall(
                    id=slot["id"] or f"call_{index}",
                    name=slot["name"],
                    arguments=slot["arguments"] or "{}",
                )
                for index, slot in sorted(buffer.items())
            ]
            yield {"type": "tool_calls", "tool_calls": calls}
        if usage:
            yield {"type": "usage", **usage}

    async def complete_json(self, messages: Sequence[Message]) -> dict:
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json={
                        "model": self.model,
                        "messages": [message.to_api() for message in messages],
                        "temperature": 0.1,
                        "response_format": {"type": "json_object"},
                    },
                )
        except httpx.HTTPError as exc:
            raise AIProviderError(f"Could not reach the AI provider: {exc.__class__.__name__}") from exc
        if response.status_code >= 400:
            raise AIProviderError(
                "AI provider rejected the request",
                details={"status": response.status_code, "provider_message": _safe_error(response)},
            )
        content = (response.json().get("choices") or [{}])[0].get("message", {}).get("content") or "{}"
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as exc:
            raise AIProviderError("AI provider did not return valid JSON") from exc
        if not isinstance(parsed, dict):
            raise AIProviderError("AI provider returned an unexpected JSON shape")
        return parsed


def _safe_error(response: httpx.Response) -> str:
    try:
        data = response.json()
        return str(data.get("error", {}).get("message", ""))[:300]
    except Exception:
        return ""


class LocalHashEmbedder:
    """Deterministic hashed bag-of-words embeddings. Offline fallback, not production quality."""

    provider = "local"

    def __init__(self, dim: int | None = None) -> None:
        self.dim = dim or settings.embedding_dim

    @staticmethod
    def _tokens(text: str) -> Iterable[str]:
        lowered = text.lower()
        words = re.findall(r"[a-z0-9']+", lowered)
        for word in words:
            yield word
            if len(word) > 4:
                for i in range(len(word) - 2):
                    yield "3:" + word[i : i + 3]

    def embed_one(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        for token in self._tokens(text):
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "big") % self.dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [round(value / norm, 6) for value in vector]

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [self.embed_one(text) for text in texts]


class APIEmbedder:
    provider: str

    def __init__(self, *, base_url: str, api_key: str, model: str, provider: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.provider = provider

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        try:
            async with httpx.AsyncClient(timeout=settings.ai_request_timeout_seconds) as client:
                response = await client.post(
                    f"{self.base_url}/embeddings",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={"model": self.model, "input": list(texts)},
                )
        except httpx.HTTPError as exc:
            raise AIProviderError(f"Embedding request failed: {exc.__class__.__name__}") from exc
        if response.status_code >= 400:
            raise AIProviderError(
                "Embedding provider rejected the request",
                details={"status": response.status_code},
            )
        data = response.json().get("data") or []
        vectors = [item.get("embedding") for item in sorted(data, key=lambda item: item.get("index", 0))]
        if len(vectors) != len(texts) or any(not isinstance(v, list) for v in vectors):
            raise AIProviderError("Embedding provider returned an unexpected payload")
        dim = settings.embedding_dim
        return [[float(x) for x in vector[:dim]] for vector in vectors]


def build_provider() -> ChatProvider:
    if not settings.ai_enabled:
        raise AIConfigurationError(
            "The AI chef is not configured on this server. " + settings.settle_ai_missing_hint
        )
    return OpenAICompatibleProvider(
        base_url=settings.ai_base_url,
        api_key=settings.ai_api_key,
        model=settings.ai_chat_model,
    )


def build_vision_provider() -> ChatProvider:
    provider = build_provider()
    provider.model = settings.vision_model or provider.model  # type: ignore[attr-defined]
    return provider


def build_embedder() -> LocalHashEmbedder | APIEmbedder:
    if settings.embedding_provider == "openai" and settings.openai_api_key:
        return APIEmbedder(
            base_url=settings.openai_base_url,
            api_key=settings.openai_api_key,
            model=settings.embedding_model,
            provider="openai",
        )
    if settings.embedding_provider == "gemini" and settings.gemini_api_key:
        return APIEmbedder(
            base_url=settings.gemini_openai_base_url,
            api_key=settings.gemini_api_key,
            model=settings.embedding_model,
            provider="gemini",
        )
    return LocalHashEmbedder()
