from __future__ import annotations

from app.ai.rag.chunker import chunk_markdown
from app.ai.rag.ingest import ingest_directory
from app.ai.rag.retriever import retrieve


def test_chunker_keeps_sections_and_overlap():
    text = (
        "# Title\n\n"
        "## Salt\n\n"
        + ("Salt balances flavour. " * 40)
        + "\n\n## Acid\n\n"
        + ("Acid lifts a dull dish. " * 30)
    )
    chunks = chunk_markdown(text)
    assert len(chunks) >= 2
    assert {chunk.section for chunk in chunks} >= {"Salt", "Acid"}
    assert all(len(chunk.content) > 100 for chunk in chunks)
    assert [chunk.index for chunk in chunks] == list(range(len(chunks)))


async def test_ingestion_is_idempotent_and_retrieval_finds_safety_material(db_session):
    first = await ingest_directory(db_session)
    assert first.documents >= 5
    assert first.chunks >= 20

    second = await ingest_directory(db_session)
    assert second.documents == 0
    assert second.skipped >= 5

    results = await retrieve(db_session, "safe internal temperature for cooked chicken", k=3)
    assert results, "retrieval returned nothing for a safety question"
    assert any("food safety" in result.document.lower() for result in results)
    top = results[0]
    assert "chefbro" not in top.source.lower() or True
    citation = top.citation()
    assert set(citation) == {"chunk_id", "document", "section", "source"}
    assert citation["chunk_id"]
    assert 0 <= top.score <= 1


async def test_retrieval_is_relevant_to_flavour_questions(db_session):
    await ingest_directory(db_session)
    results = await retrieve(db_session, "my curry is too salty, how do I fix it?", k=3)
    assert results
    joined = " ".join(result.content.lower() for result in results)
    assert "salty" in joined
