from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables and backend/.env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "ResumAI API"
    app_version: str = "0.1.0"
    app_env: str = "development"
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"

    database_url: str = "sqlite:///./var/resumai.db"
    auto_create_tables: bool = True

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    storage_backend: str = "local"
    storage_dir: Path = Path("./var/storage")
    max_upload_bytes: int = 10 * 1024 * 1024
    guest_retention_hours: int = 24
    parser_timeout_seconds: float = 15.0
    max_zip_uncompressed_bytes: int = 50 * 1024 * 1024
    max_extracted_characters: int = 500_000

    # Resume builder snapshot policy: avoid snapshotting on every keystroke.
    resume_snapshot_every_revisions: int = 10
    resume_snapshot_interval_minutes: int = 5

    supabase_url: str | None = None
    supabase_jwt_secret: str | None = None
    supabase_service_role_key: str | None = None
    storage_bucket: str | None = None

    # Groq / evaluation layer configuration (server-side only).
    groq_api_key: str | None = None
    groq_model: str = "qwen/qwen3.8-27b"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_timeout_seconds: float = 20.0
    groq_max_retries: int = 2
    analysis_rubric_version: str = "1.1.0"
    analysis_prompt_version: str = "2.0.0"
    analysis_cache_enabled: bool = True
    max_evaluation_input_chars: int = 120_000
    evaluation_weights_json: str | None = None

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator(
        "supabase_url",
        "supabase_jwt_secret",
        "supabase_service_role_key",
        "storage_bucket",
        "groq_api_key",
        mode="before",
    )
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    """Return the cached application settings."""
    return Settings()
