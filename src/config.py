"""Configuration management for the Shramii Voice AI Agent."""

from __future__ import annotations

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables."""

    gemini_api_key: str
    gemini_model: str
    gemini_embedding_model: str
    use_mock_llm: bool
    use_live_db: bool
    langsmith_tracing: bool
    langsmith_api_key: str
    langsmith_project: str
    postgres_uri: str
    mongodb_uri: str
    mongodb_db_name: str

    @classmethod
    def from_env(cls) -> "Settings":
        """Build Settings from current environment variables."""
        return cls(
            gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            gemini_embedding_model=os.getenv(
                "GEMINI_EMBEDDING_MODEL", "models/text-embedding-004"
            ),
            use_mock_llm=os.getenv("USE_MOCK_LLM", "false").lower() in ("1", "true", "yes"),
            use_live_db=os.getenv("USE_LIVE_DB", "false").lower() in ("1", "true", "yes"),
            langsmith_tracing=os.getenv("LANGSMITH_TRACING", "false").lower()
            in ("1", "true", "yes"),
            langsmith_api_key=os.getenv("LANGSMITH_API_KEY", ""),
            langsmith_project=os.getenv("LANGSMITH_PROJECT", "shramii-voice-ai-agent"),
            postgres_uri=os.getenv(
                "POSTGRES_URI",
                "postgresql://postgres:postgres@localhost:5432/shramii_voice_ai",
            ),
            mongodb_uri=os.getenv("MONGODB_URI", "mongodb://localhost:27017"),
            mongodb_db_name=os.getenv("MONGODB_DB_NAME", "shramii_voice_ai"),
        )

    def validate_for_live_llm(self) -> None:
        """Raise ValueError if live Gemini API is enabled without a key."""
        if not self.use_mock_llm and not self.gemini_api_key:
            raise ValueError(
                "GEMINI_API_KEY is required when USE_MOCK_LLM is false. "
                "Set GEMINI_API_KEY in .env or set USE_MOCK_LLM=true for deterministic tests."
            )

    def validate_databases(self) -> None:
        """Ensure database URIs are non-empty."""
        if not self.postgres_uri:
            raise ValueError("POSTGRES_URI is not configured. See .env.example.")
        if not self.mongodb_uri:
            raise ValueError("MONGODB_URI is not configured. See .env.example.")


def get_settings() -> Settings:
    """Return current application settings."""
    return Settings.from_env()
