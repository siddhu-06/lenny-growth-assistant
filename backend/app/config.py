from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"
    database_url: str = "sqlite+aiosqlite:///./lenny.db"
    public_api_url: str = "http://localhost:8000"
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    llm_provider: str = "ollama"
    llm_model: str = "qwen2.5:3b"
    ollama_base_url: str = "http://localhost:11434"
    pi_command: str = "pi"
    pi_timeout_seconds: int = 180
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-4-20250514"
    openai_model: str = "gpt-5-mini"

    transcript_repository: str = "https://github.com/ChatPRD/lennys-podcast-transcripts"
    transcript_ref: str = "main"
    transcript_data_dir: Path = Path("data/transcripts")
    auto_ingest: bool = False
    auto_ingest_limit: int = 20
    retrieval_limit: int = 8
    admin_token: str | None = None

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("llm_provider")
    @classmethod
    def validate_provider(cls, value: str) -> str:
        normalized = value.lower().strip()
        if normalized not in {"ollama", "anthropic", "openai"}:
            raise ValueError("LLM_PROVIDER must be ollama, anthropic, or openai")
        return normalized

    @property
    def effective_model(self) -> str:
        if self.llm_provider == "anthropic" and self.llm_model == "qwen2.5:3b":
            return self.anthropic_model
        if self.llm_provider == "openai" and self.llm_model == "qwen2.5:3b":
            return self.openai_model
        return self.llm_model


@lru_cache
def get_settings() -> Settings:
    return Settings()
