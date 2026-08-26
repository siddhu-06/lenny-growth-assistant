import json

from httpx import ASGITransport, AsyncClient

from app.agent import AgentResult, PiAgentGateway
from app.database import SessionFactory
from app.main import app
from app.models import TranscriptChunk, TranscriptSource


async def fake_generate(self, prompt: str, *, request_id: str, session_id: str) -> AgentResult:
    return AgentResult(
        text=json.dumps({"answer": "A grounded answer [S1].", "artifact": None}),
        latency_ms=12,
        usage={},
    )


async def test_sessions_remain_isolated(monkeypatch):
    monkeypatch.setattr(PiAgentGateway, "generate", fake_generate)
    async with SessionFactory() as db:
        source = TranscriptSource(
            slug="pmf",
            guest="Product Leader",
            title="Product-market fit",
            repository_path="episodes/pmf/transcript.md",
            content_hash="b" * 64,
        )
        db.add(source)
        await db.flush()
        db.add(
            TranscriptChunk(
                source_id=source.id,
                ordinal=0,
                content="Product market fit means users repeatedly return to the product.",
                token_estimate=14,
            )
        )
        await db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        first = (await client.post("/api/sessions", json={})).json()
        second = (await client.post("/api/sessions", json={})).json()
        response = await client.post(
            f"/api/sessions/{first['id']}/messages",
            json={"content": "What does product market fit mean?", "mode": "answer"},
        )
        assert response.status_code == 201, response.text
        first_detail = (await client.get(f"/api/sessions/{first['id']}")).json()
        second_detail = (await client.get(f"/api/sessions/{second['id']}")).json()

    assert len(first_detail["messages"]) == 2
    assert first_detail["title"] == "What does product market fit mean?"
    assert first_detail["messages"][1]["citations"][0]["id"] == "S1"
    assert second_detail["messages"] == []
