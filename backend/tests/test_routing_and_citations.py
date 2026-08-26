import uuid

from app.orchestrator import extract_json_payload, validate_citations
from app.schemas import ChatMode, SourceCitation
from app.skills import SkillRouter


def citation(identifier: str) -> SourceCitation:
    return SourceCitation(
        id=identifier,
        source_id=uuid.uuid4(),
        guest="Guest",
        title="Episode",
        repository_path="episodes/guest/transcript.md",
        excerpt="Evidence",
        ordinal=0,
        score=1.0,
    )


def test_router_honors_explicit_mode_and_natural_intent():
    router = SkillRouter()
    assert router.route(ChatMode.html, "write anything").artifact_kind == "html"
    assert router.route(ChatMode.auto, "Create a Ship 30 essay").name == "ship30"
    assert router.route(ChatMode.auto, "What is product-market fit?").name == "grounded-answer"


def test_citation_validation_rejects_unknown_ids():
    valid, grounded = validate_citations("Supported [S1], invented [S9].", [citation("S1")])
    assert [item["id"] for item in valid] == ["S1"]
    assert grounded is False


def test_json_extraction_handles_code_fence_and_plain_fallback():
    payload = extract_json_payload('```json\n{"answer":"Hi","artifact":null}\n```')
    assert payload["answer"] == "Hi"
    assert extract_json_payload("Plain response")["answer"] == "Plain response"
