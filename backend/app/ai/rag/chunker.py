"""Markdown-aware chunking.

Splits on headings, then packs paragraphs up to a character budget with overlap so a sentence
split across two chunks is still retrievable from either side. Section headings are carried as
metadata because citations must name a section a reader can find.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

TARGET_CHARS = 900
OVERLAP_CHARS = 120
MIN_CHARS = 120


@dataclass
class Chunk:
    index: int
    section: str
    content: str


def _split_sections(text: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    current_title = "Overview"
    buffer: list[str] = []
    for line in text.splitlines():
        heading = re.match(r"^(#{1,4})\s+(.*)$", line.strip())
        if heading:
            if buffer:
                sections.append((current_title, "\n".join(buffer).strip()))
                buffer = []
            current_title = heading.group(2).strip()
            continue
        buffer.append(line)
    if buffer:
        sections.append((current_title, "\n".join(buffer).strip()))
    return [(title, body) for title, body in sections if body]


def chunk_markdown(text: str) -> list[Chunk]:
    chunks: list[Chunk] = []
    index = 0
    for title, body in _split_sections(text):
        paragraphs = [part.strip() for part in re.split(r"\n\s*\n", body) if part.strip()]
        current = ""
        for paragraph in paragraphs:
            if not current:
                current = paragraph
            elif len(current) + len(paragraph) + 2 <= TARGET_CHARS:
                current = f"{current}\n\n{paragraph}"
            else:
                chunks.append(Chunk(index=index, section=title, content=current))
                index += 1
                tail = current[-OVERLAP_CHARS:] if len(current) > OVERLAP_CHARS else current
                current = f"{tail}\n\n{paragraph}".strip() if tail else paragraph
        if current:
            if len(current) < MIN_CHARS and chunks and chunks[-1].section == title:
                chunks[-1].content = f"{chunks[-1].content}\n\n{current}".strip()
            else:
                chunks.append(Chunk(index=index, section=title, content=current))
                index += 1
    return chunks
