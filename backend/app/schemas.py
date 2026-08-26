import uuid
from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class ChatMode(StrEnum):
    auto = "auto"
    answer = "answer"
    ship30 = "ship30"
    markdown = "markdown"
    html = "html"


class SourceCitation(BaseModel):
    id: str
    source_id: uuid.UUID
    guest: str
    title: str
    publish_date: date | None = None
    url: str | None = None
    repository_path: str
    excerpt: str
    ordinal: int
    score: float


class ArtifactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    title: str
    content: str
    created_at: datetime


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    content: str
    mode: str
    citations: list[SourceCitation] = Field(default_factory=list)
    grounded: bool | None = None
    latency_ms: int | None = None
    error_code: str | None = None
    created_at: datetime
    artifact: ArtifactOut | None = None


class SessionCreate(BaseModel):
    title: str | None = Field(default=None, max_length=160)
    user_metadata: dict = Field(default_factory=dict)


class SessionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    provider: str
    model: str
    created_at: datetime
    updated_at: datetime


class SessionDetail(SessionSummary):
    user_metadata: dict
    messages: list[MessageOut]
    artifacts: list[ArtifactOut]


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=5000)
    mode: ChatMode = ChatMode.auto


class MessageResult(BaseModel):
    user_message: MessageOut
    assistant_message: MessageOut
    artifact: ArtifactOut | None = None


class ConfigOut(BaseModel):
    provider: str
    model: str
    local: bool
    corpus_limit: int | None
    available_modes: list[str]


class HealthComponent(BaseModel):
    status: str
    detail: str | int | None = None


class HealthOut(BaseModel):
    status: str
    components: dict[str, HealthComponent]
