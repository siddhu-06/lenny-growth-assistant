import json
import re
import time
import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent import PiAgentGateway
from app.config import Settings
from app.errors import AppError
from app.logging import logger
from app.models import Artifact, ChatSession, Message
from app.retrieval import Retriever
from app.schemas import MessageCreate, SourceCitation
from app.skills import SkillRouter
from app.skills.prompts import build_agent_prompt

CITATION_RE = re.compile(r"\[(S\d+)\]")


@dataclass(slots=True)
class TurnResult:
    user_message: Message
    assistant_message: Message
    artifact: Artifact | None


def extract_json_payload(raw: str) -> dict:
    stripped = raw.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*", "", stripped)
        stripped = re.sub(r"\s*```$", "", stripped)
    try:
        payload = json.loads(stripped)
    except json.JSONDecodeError:
        start, end = stripped.find("{"), stripped.rfind("}")
        if start < 0 or end <= start:
            return {"answer": stripped, "artifact": None}
        try:
            payload = json.loads(stripped[start : end + 1])
        except json.JSONDecodeError:
            return {"answer": stripped, "artifact": None}
    return payload if isinstance(payload, dict) else {"answer": stripped, "artifact": None}


def validate_citations(text: str, evidence: list[SourceCitation]) -> tuple[list[dict], bool]:
    allowed = {item.id: item for item in evidence}
    referenced = list(dict.fromkeys(CITATION_RE.findall(text)))
    valid = [allowed[item].model_dump(mode="json") for item in referenced if item in allowed]
    invalid = [item for item in referenced if item not in allowed]
    return valid, bool(valid) and not invalid


class ConversationOrchestrator:
    def __init__(self, settings: Settings, gateway: PiAgentGateway | None = None) -> None:
        self.settings = settings
        self.retriever = Retriever(settings.retrieval_limit)
        self.router = SkillRouter()
        self.gateway = gateway or PiAgentGateway(settings)

    async def run_turn(
        self,
        db: AsyncSession,
        session_id: uuid.UUID,
        request: MessageCreate,
        request_id: str,
    ) -> TurnResult:
        chat = await db.scalar(select(ChatSession).where(ChatSession.id == session_id))
        if chat is None:
            raise AppError(
                "session_not_found", "The requested session does not exist.", status_code=404
            )

        prior_message = await db.scalar(
            select(Message.id).where(Message.session_id == session_id).limit(1)
        )
        user_message = Message(
            session_id=session_id,
            role="user",
            content=request.content.strip(),
            mode=request.mode.value,
        )
        db.add(user_message)
        if prior_message is None:
            chat.title = self._derive_title(request.content)
        chat.updated_at = func.now()
        await db.commit()
        await db.refresh(user_message)

        started = time.perf_counter()
        evidence = await self.retriever.search(db, request.content)
        skill = self.router.route(request.mode, request.content)
        logger.info(
            "turn_routed",
            request_id=request_id,
            session_id=str(session_id),
            skill=skill.identifier,
            retrieval_count=len(evidence),
        )
        if not evidence:
            assistant = Message(
                session_id=session_id,
                role="assistant",
                content=(
                    "I couldn't find enough support in the indexed Lenny's Podcast transcripts "
                    "to answer that reliably. Try naming the product stage, growth motion, or "
                    "decision you want to explore."
                ),
                mode=skill.mode.value,
                citations=[],
                grounded=False,
                latency_ms=int((time.perf_counter() - started) * 1000),
                error_code="empty_retrieval",
            )
            db.add(assistant)
            await db.commit()
            await db.refresh(assistant)
            return TurnResult(user_message, assistant, None)

        history_rows = await db.execute(
            select(Message)
            .where(Message.session_id == session_id, Message.id != user_message.id)
            .order_by(Message.created_at.desc())
            .limit(8)
        )
        history_messages = list(reversed(history_rows.scalars().all()))
        prompt = build_agent_prompt(
            skill=skill,
            question=request.content,
            history=[(item.role, item.content) for item in history_messages],
            citations=evidence,
        )
        agent_result = await self.gateway.generate(
            prompt, request_id=request_id, session_id=str(session_id)
        )
        payload = extract_json_payload(agent_result.text)
        answer = str(payload.get("answer") or "").strip() or agent_result.text
        artifact_payload = (
            payload.get("artifact") if isinstance(payload.get("artifact"), dict) else None
        )
        citation_text = answer
        if artifact_payload:
            citation_text += "\n" + str(artifact_payload.get("content") or "")
        citations, grounded = validate_citations(citation_text, evidence)

        assistant = Message(
            session_id=session_id,
            role="assistant",
            content=answer[:40000],
            mode=skill.mode.value,
            citations=citations,
            grounded=grounded,
            latency_ms=agent_result.latency_ms,
        )
        db.add(assistant)
        await db.flush()
        artifact = None
        if skill.artifact_kind and artifact_payload:
            kind = str(artifact_payload.get("kind") or skill.artifact_kind).lower()
            if kind not in {"markdown", "html"}:
                kind = skill.artifact_kind
            content = str(artifact_payload.get("content") or "").replace("\x00", "")[:120000]
            if content:
                artifact = Artifact(
                    session_id=session_id,
                    message_id=assistant.id,
                    kind=kind,
                    title=str(artifact_payload.get("title") or "Untitled artifact")[:180],
                    content=content,
                )
                db.add(artifact)
        await db.commit()
        await db.refresh(assistant, attribute_names=["artifact"])
        if artifact:
            await db.refresh(artifact)
        return TurnResult(user_message, assistant, artifact)

    @staticmethod
    def _derive_title(content: str) -> str:
        compact = re.sub(r"\s+", " ", content).strip()
        return compact if len(compact) <= 58 else compact[:55].rstrip() + "..."
