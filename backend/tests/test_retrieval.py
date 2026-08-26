from sqlalchemy.ext.asyncio import AsyncSession

from app.models import TranscriptChunk, TranscriptSource
from app.retrieval import Retriever


async def test_portable_retrieval_ranks_matching_chunk(db_session: AsyncSession):
    source = TranscriptSource(
        slug="growth-guest",
        guest="Growth Guest",
        title="Finding a Growth Loop",
        repository_path="episodes/growth-guest/transcript.md",
        content_hash="a" * 64,
    )
    db_session.add(source)
    await db_session.flush()
    db_session.add_all(
        [
            TranscriptChunk(
                source_id=source.id,
                ordinal=0,
                content="A repeatable growth loop compounds acquisition and retention.",
                token_estimate=12,
            ),
            TranscriptChunk(
                source_id=source.id,
                ordinal=3,
                content="Hiring leaders requires a clear scorecard.",
                token_estimate=9,
            ),
        ]
    )
    await db_session.commit()

    results = await Retriever(limit=4).search(db_session, "repeatable growth loop")
    assert results[0].guest == "Growth Guest"
    assert "growth loop" in results[0].excerpt
