import asyncio
import hashlib
import io
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path, PurePosixPath

import httpx
import yaml
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.database import SessionFactory, create_schema
from app.logging import configure_logging, logger
from app.models import TranscriptChunk, TranscriptSource


@dataclass(slots=True)
class ParsedTranscript:
    slug: str
    guest: str
    title: str
    publish_date: date | None
    youtube_url: str | None
    repository_path: str
    content_hash: str
    content: str


def chunk_text(content: str, target_chars: int = 1200, overlap_chars: int = 180) -> list[str]:
    paragraphs = [
        re.sub(r"\s+", " ", part).strip() for part in content.splitlines() if part.strip()
    ]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        if current and len(current) + len(paragraph) + 1 > target_chars:
            chunks.append(current)
            overlap = current[-overlap_chars:]
            boundary = overlap.find(" ")
            current = overlap[boundary + 1 :] if boundary >= 0 else overlap
        current = f"{current}\n{paragraph}".strip()
    if current:
        chunks.append(current)
    return chunks


def parse_transcript(path: Path, root: Path) -> ParsedTranscript | None:
    raw = path.read_text(encoding="utf-8", errors="replace")
    parts = raw.split("---", 2)
    if len(parts) < 3:
        return None
    metadata = yaml.safe_load(parts[1]) or {}
    body = parts[2].strip()
    if not body:
        return None
    published = metadata.get("publish_date")
    if isinstance(published, str):
        try:
            published = date.fromisoformat(published[:10])
        except ValueError:
            published = None
    return ParsedTranscript(
        slug=path.parent.name,
        guest=str(metadata.get("guest") or path.parent.name.replace("-", " ").title()),
        title=str(metadata.get("title") or path.parent.name.replace("-", " ").title()),
        publish_date=published if isinstance(published, date) else None,
        youtube_url=metadata.get("youtube_url"),
        repository_path=path.relative_to(root).as_posix(),
        content_hash=hashlib.sha256(raw.encode("utf-8")).hexdigest(),
        content=body,
    )


async def download_archive(settings: Settings) -> Path:
    destination = settings.transcript_data_dir
    destination.mkdir(parents=True, exist_ok=True)
    marker = destination / ".source-ref"
    episodes = destination / "episodes"
    if (
        episodes.exists()
        and marker.exists()
        and marker.read_text().strip() == settings.transcript_ref
    ):
        return destination

    repo = settings.transcript_repository.removesuffix(".git")
    archive_url = f"{repo}/archive/refs/heads/{settings.transcript_ref}.zip"
    logger.info("transcript_download_started", url=archive_url)
    async with httpx.AsyncClient(timeout=120, follow_redirects=True) as client:
        response = await client.get(archive_url)
        response.raise_for_status()

    with tempfile.TemporaryDirectory(prefix="lenny-transcripts-") as temporary:
        temp_root = Path(temporary)
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            for member in archive.infolist():
                relative = PurePosixPath(member.filename)
                if relative.is_absolute() or ".." in relative.parts:
                    raise ValueError("Unsafe path in transcript archive")
            archive.extractall(temp_root)
        extracted_root = next(temp_root.iterdir())
        staged = temp_root / "staged-episodes"
        shutil.copytree(extracted_root / "episodes", staged)
        if episodes.exists():
            shutil.rmtree(episodes)
        shutil.move(staged, episodes)
    marker.write_text(settings.transcript_ref, encoding="utf-8")
    logger.info("transcript_download_completed", destination=str(destination))
    return destination


async def ingest_transcripts(
    db: AsyncSession, settings: Settings, limit: int | None = None
) -> dict:
    root = await download_archive(settings)
    files = sorted((root / "episodes").glob("*/transcript.md"))
    if limit and limit > 0:
        files = files[:limit]

    inserted = updated = skipped = chunks_written = 0
    for path in files:
        transcript = parse_transcript(path, root)
        if transcript is None:
            continue
        existing = await db.scalar(
            select(TranscriptSource).where(TranscriptSource.slug == transcript.slug)
        )
        if existing and existing.content_hash == transcript.content_hash:
            skipped += 1
            continue
        if existing:
            source = existing
            await db.execute(delete(TranscriptChunk).where(TranscriptChunk.source_id == source.id))
            updated += 1
        else:
            source = TranscriptSource(slug=transcript.slug)
            db.add(source)
            inserted += 1
        source.guest = transcript.guest
        source.title = transcript.title
        source.publish_date = transcript.publish_date
        source.youtube_url = transcript.youtube_url
        source.repository_path = transcript.repository_path
        source.content_hash = transcript.content_hash
        await db.flush()
        chunks = chunk_text(transcript.content)
        db.add_all(
            [
                TranscriptChunk(
                    source_id=source.id,
                    ordinal=index,
                    content=chunk,
                    token_estimate=max(1, len(chunk) // 4),
                )
                for index, chunk in enumerate(chunks)
            ]
        )
        chunks_written += len(chunks)
    await db.commit()
    total = await db.scalar(select(func.count()).select_from(TranscriptChunk))
    result = {
        "sources_seen": len(files),
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
        "chunks_written": chunks_written,
        "total_chunks": total or 0,
    }
    logger.info("transcript_ingestion_completed", **result)
    return result


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    await create_schema()
    async with SessionFactory() as db:
        limit = settings.auto_ingest_limit or None
        await ingest_transcripts(db, settings, limit)


if __name__ == "__main__":
    asyncio.run(main())
