import math
import re
from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import TranscriptChunk
from app.schemas import SourceCitation

WORD_RE = re.compile(r"[a-z0-9][a-z0-9'-]+", re.IGNORECASE)


@dataclass(slots=True)
class RetrievalHit:
    chunk: TranscriptChunk
    score: float


class Retriever:
    def __init__(self, limit: int = 8) -> None:
        self.limit = limit

    async def search(self, db: AsyncSession, query: str) -> list[SourceCitation]:
        if db.bind and db.bind.dialect.name == "postgresql":
            hits = await self._postgres_search(db, query)
        else:
            hits = await self._portable_search(db, query)
        return self._to_citations(self._deduplicate(hits)[: self.limit])

    async def _postgres_search(self, db: AsyncSession, query: str) -> list[RetrievalHit]:
        sql = text(
            """
            SELECT c.id,
                   ts_rank_cd(
                     to_tsvector('english', c.content),
                     websearch_to_tsquery('english', :query)
                   ) AS score
            FROM transcript_chunks c
            WHERE to_tsvector('english', c.content)
                  @@ websearch_to_tsquery('english', :query)
            ORDER BY score DESC
            LIMIT :candidate_limit
            """
        )
        rows = (await db.execute(sql, {"query": query, "candidate_limit": self.limit * 4})).all()
        if not rows:
            return []
        scores = {row.id: float(row.score) for row in rows}
        result = await db.execute(
            select(TranscriptChunk)
            .where(TranscriptChunk.id.in_(scores))
            .options(selectinload(TranscriptChunk.source))
        )
        chunks = {chunk.id: chunk for chunk in result.scalars()}
        return [RetrievalHit(chunks[row.id], scores[row.id]) for row in rows if row.id in chunks]

    async def _portable_search(self, db: AsyncSession, query: str) -> list[RetrievalHit]:
        terms = set(WORD_RE.findall(query.lower()))
        if not terms:
            return []
        result = await db.execute(
            select(TranscriptChunk).options(selectinload(TranscriptChunk.source))
        )
        hits: list[RetrievalHit] = []
        for chunk in result.scalars():
            words = WORD_RE.findall(chunk.content.lower())
            counts = {term: words.count(term) for term in terms}
            overlap = sum(1 + math.log(count) for count in counts.values() if count)
            if overlap:
                hits.append(RetrievalHit(chunk=chunk, score=overlap / math.sqrt(len(words) + 1)))
        return sorted(hits, key=lambda hit: hit.score, reverse=True)[: self.limit * 4]

    @staticmethod
    def _deduplicate(hits: list[RetrievalHit]) -> list[RetrievalHit]:
        kept: list[RetrievalHit] = []
        seen_ordinals: dict[object, list[int]] = {}
        for hit in hits:
            ordinals = seen_ordinals.setdefault(hit.chunk.source_id, [])
            if any(abs(hit.chunk.ordinal - previous) <= 1 for previous in ordinals):
                continue
            ordinals.append(hit.chunk.ordinal)
            kept.append(hit)
        return kept

    @staticmethod
    def _to_citations(hits: list[RetrievalHit]) -> list[SourceCitation]:
        citations = []
        for index, hit in enumerate(hits, start=1):
            source = hit.chunk.source
            citations.append(
                SourceCitation(
                    id=f"S{index}",
                    source_id=source.id,
                    guest=source.guest,
                    title=source.title,
                    publish_date=source.publish_date,
                    url=source.youtube_url,
                    repository_path=source.repository_path,
                    excerpt=hit.chunk.content[:900],
                    ordinal=hit.chunk.ordinal,
                    score=round(hit.score, 5),
                )
            )
        return citations
