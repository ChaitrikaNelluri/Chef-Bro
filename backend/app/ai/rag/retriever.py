"""Retrieval over the culinary knowledge base.

PostgreSQL uses pgvector's cosine distance operator; other dialects load the candidate set and
score with plain Python. The interface and the returned metadata are identical, so callers (and
citations) do not branch on the backend. The fallback is O(n) per query — fine for a curated
knowledge base, documented as such.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.provider import build_embedder
from app.models.catalog import KnowledgeChunk, KnowledgeDocument


@dataclass
class Retrieved:
    chunk_id: str
    document: str
    section: str
    source: str
    content: str
    score: float

    def citation(self) -> dict:
        return {
            "chunk_id": self.chunk_id,
            "document": self.document,
            "section": self.section,
            "source": self.source,
        }


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if not norm_a or not norm_b:
        return 0.0
    return dot / (norm_a * norm_b)


async def retrieve(
    session: AsyncSession,
    query: str,
    *,
    k: int = 4,
    category: str | None = None,
    min_score: float = 0.05,
) -> list[Retrieved]:
    query = (query or "").strip()
    if not query:
        return []
    embedder = build_embedder()
    vector = (await embedder.embed([query]))[0]
    dialect = session.bind.dialect.name if session.bind is not None else "sqlite"

    if dialect == "postgresql":
        distance = KnowledgeChunk.embedding.cosine_distance(vector)
        stmt = (
            select(KnowledgeChunk, KnowledgeDocument, distance.label("distance"))
            .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
            .where(KnowledgeChunk.embedding.is_not(None))
            .order_by(distance)
            .limit(k)
        )
        if category:
            stmt = stmt.where(KnowledgeDocument.category == category)
        rows = (await session.execute(stmt)).all()
        results = [
            Retrieved(
                chunk_id=str(chunk.id),
                document=document.title,
                section=chunk.section,
                source=document.source,
                content=chunk.content,
                score=round(1.0 - float(distance_value), 4),
            )
            for chunk, document, distance_value in rows
        ]
    else:
        stmt = select(KnowledgeChunk, KnowledgeDocument).join(
            KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id
        )
        if category:
            stmt = stmt.where(KnowledgeDocument.category == category)
        rows = (await session.execute(stmt)).all()
        scored = [
            Retrieved(
                chunk_id=str(chunk.id),
                document=document.title,
                section=chunk.section,
                source=document.source,
                content=chunk.content,
                score=round(_cosine(vector, list(chunk.embedding or [])), 4),
            )
            for chunk, document in rows
        ]
        scored.sort(key=lambda item: -item.score)
        results = scored[:k]

    return [item for item in results if item.score >= min_score]
