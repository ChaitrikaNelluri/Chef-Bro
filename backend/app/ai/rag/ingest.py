"""Knowledge base ingestion.

Each `.md` file starts with a small front-matter block:

    ---
    title: Knife skills and prep
    source: Chef Bro kitchen notes (original text)
    category: technique
    revision: 2026-01-10
    ---

Documents are content-hashed so re-running ingestion is idempotent; changed files replace their
chunks. Only material we are allowed to use goes here — the seed knowledge base is original text
written for this project.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.provider import build_embedder
from app.ai.rag.chunker import chunk_markdown
from app.core.config import settings
from app.models.catalog import KnowledgeChunk, KnowledgeDocument

logger = logging.getLogger("chefbro.rag")


@dataclass
class IngestReport:
    documents: int = 0
    chunks: int = 0
    skipped: int = 0
    files: list[str] | None = None

    def as_dict(self) -> dict:
        return {
            "documents": self.documents,
            "chunks": self.chunks,
            "skipped": self.skipped,
            "files": self.files or [],
        }


def parse_front_matter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    meta: dict[str, str] = {}
    for line in parts[1].splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip().lower()] = value.strip()
    return meta, parts[2].lstrip("\n")


async def ingest_directory(session: AsyncSession, directory: Path | None = None) -> IngestReport:
    directory = directory or (settings.seed_dir / "knowledge_base")
    report = IngestReport(files=[])
    if not directory.exists():
        logger.warning("knowledge_base_missing dir=%s", directory)
        return report

    embedder = build_embedder()
    for path in sorted(directory.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        meta, body = parse_front_matter(raw)
        content_hash = hashlib.sha256(body.encode("utf-8")).hexdigest()
        existing = (
            await session.execute(
                select(KnowledgeDocument).where(KnowledgeDocument.content_hash == content_hash)
            )
        ).scalar_one_or_none()
        if existing:
            report.skipped += 1
            continue

        title = meta.get("title") or path.stem.replace("-", " ").title()
        document = KnowledgeDocument(
            title=title,
            source=meta.get("source") or "Chef Bro kitchen notes",
            license=meta.get("license") or "original text",
            category=meta.get("category") or "general",
            revision_date=meta.get("revision") or "",
            content_hash=content_hash,
        )
        session.add(document)
        await session.flush()

        chunks = chunk_markdown(body)
        if not chunks:
            continue
        vectors = await embedder.embed([chunk.content for chunk in chunks])
        for chunk, vector in zip(chunks, vectors, strict=True):
            session.add(
                KnowledgeChunk(
                    document_id=document.id,
                    chunk_index=chunk.index,
                    section=chunk.section[:200],
                    content=chunk.content,
                    token_estimate=len(chunk.content) // 4,
                    embedding=vector,
                )
            )
        document.chunk_count = len(chunks)
        report.documents += 1
        report.chunks += len(chunks)
        report.files.append(path.name)
        logger.info("ingested document=%s chunks=%s", path.name, len(chunks))

    await session.commit()
    return report


async def reset_knowledge_base(session: AsyncSession) -> int:
    chunks = len((await session.execute(select(KnowledgeChunk.id))).scalars().all())
    await session.execute(delete(KnowledgeChunk))
    await session.execute(delete(KnowledgeDocument))
    await session.commit()
    return chunks
