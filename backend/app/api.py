import shutil
import uuid

import httpx
from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import Settings, get_settings
from app.database import get_db
from app.errors import AppError
from app.ingestion import ingest_transcripts
from app.models import ChatSession, Message, TranscriptChunk
from app.orchestrator import ConversationOrchestrator
from app.schemas import (
    ConfigOut,
    HealthComponent,
    HealthOut,
    MessageCreate,
    MessageOut,
    MessageResult,
    SessionCreate,
    SessionDetail,
    SessionSummary,
)

router = APIRouter(prefix="/api")


def settings_dependency() -> Settings:
    return get_settings()


async def load_session(db: AsyncSession, session_id: uuid.UUID) -> ChatSession:
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.id == session_id)
        .options(
            selectinload(ChatSession.messages).selectinload(Message.artifact),
            selectinload(ChatSession.artifacts),
        )
    )
    chat = result.scalar_one_or_none()
    if chat is None:
        raise AppError(
            "session_not_found", "The requested session does not exist.", status_code=404
        )
    return chat


@router.get("/config", response_model=ConfigOut)
async def config(settings: Settings = Depends(settings_dependency)) -> ConfigOut:
    return ConfigOut(
        provider=settings.llm_provider,
        model=settings.effective_model,
        local=settings.llm_provider == "ollama",
        corpus_limit=settings.auto_ingest_limit or None,
        available_modes=["auto", "answer", "ship30", "markdown", "html"],
    )


@router.get("/health", response_model=HealthOut)
async def health(
    db: AsyncSession = Depends(get_db), settings: Settings = Depends(settings_dependency)
) -> HealthOut:
    components: dict[str, HealthComponent] = {}
    try:
        await db.execute(text("SELECT 1"))
        components["database"] = HealthComponent(status="ok")
        count = await db.scalar(select(func.count()).select_from(TranscriptChunk))
        components["corpus"] = HealthComponent(
            status="ok" if count else "empty", detail=int(count or 0)
        )
    except Exception:
        components["database"] = HealthComponent(status="error", detail="connection failed")
        components["corpus"] = HealthComponent(status="unknown")
    components["pi"] = HealthComponent(
        status="ok" if shutil.which(settings.pi_command) else "error",
        detail=settings.pi_command,
    )
    if settings.llm_provider == "ollama":
        try:
            async with httpx.AsyncClient(timeout=1.5) as client:
                response = await client.get(f"{settings.ollama_base_url}/api/tags")
                response.raise_for_status()
            components["model"] = HealthComponent(
                status="ok", detail=f"ollama/{settings.effective_model}"
            )
        except Exception:
            components["model"] = HealthComponent(status="error", detail="Ollama is not reachable")
    else:
        key_present = bool(
            settings.anthropic_api_key
            if settings.llm_provider == "anthropic"
            else settings.openai_api_key
        )
        components["model"] = HealthComponent(
            status="ok" if key_present else "error",
            detail=f"{settings.llm_provider}/{settings.effective_model}",
        )
    ready = (
        all(component.status == "ok" for name, component in components.items() if name != "corpus")
        and components["corpus"].status == "ok"
    )
    return HealthOut(status="ready" if ready else "degraded", components=components)


@router.post("/sessions", response_model=SessionSummary, status_code=201)
async def create_session(
    payload: SessionCreate,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(settings_dependency),
) -> ChatSession:
    chat = ChatSession(
        title=payload.title or "New research",
        user_metadata=payload.user_metadata,
        provider=settings.llm_provider,
        model=settings.effective_model,
    )
    db.add(chat)
    await db.commit()
    await db.refresh(chat)
    return chat


@router.get("/sessions", response_model=list[SessionSummary])
async def list_sessions(db: AsyncSession = Depends(get_db)) -> list[ChatSession]:
    result = await db.execute(select(ChatSession).order_by(ChatSession.updated_at.desc()).limit(50))
    return list(result.scalars())


@router.get("/sessions/{session_id}", response_model=SessionDetail)
async def get_session(session_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> ChatSession:
    return await load_session(db, session_id)


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_session(session_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> Response:
    result = await db.execute(delete(ChatSession).where(ChatSession.id == session_id))
    if result.rowcount == 0:
        raise AppError(
            "session_not_found", "The requested session does not exist.", status_code=404
        )
    await db.commit()
    return Response(status_code=204)


@router.post("/sessions/{session_id}/messages", response_model=MessageResult, status_code=201)
async def create_message(
    session_id: uuid.UUID,
    payload: MessageCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(settings_dependency),
) -> MessageResult:
    orchestrator = ConversationOrchestrator(settings)
    result = await orchestrator.run_turn(
        db, session_id, payload, getattr(request.state, "request_id", str(uuid.uuid4()))
    )
    # Reload relationships before response serialization.
    chat = await load_session(db, session_id)
    messages = {message.id: message for message in chat.messages}
    user = MessageOut.model_validate(messages[result.user_message.id])
    assistant = MessageOut.model_validate(messages[result.assistant_message.id])
    return MessageResult(
        user_message=user,
        assistant_message=assistant,
        artifact=assistant.artifact,
    )


@router.post("/knowledge/refresh")
async def refresh_knowledge(
    x_admin_token: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(settings_dependency),
) -> dict:
    if not settings.admin_token:
        raise AppError("refresh_disabled", "Remote refresh is not enabled.", status_code=404)
    if x_admin_token != settings.admin_token:
        raise AppError("invalid_admin_token", "The admin token is invalid.", status_code=403)
    return await ingest_transcripts(db, settings, settings.auto_ingest_limit or None)
