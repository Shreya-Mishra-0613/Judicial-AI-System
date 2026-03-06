"""
app/core/config.py
──────────────────
Central application configuration loaded from environment variables.
All secrets must be provided in .env — never hard-coded.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── App ──────────────────────────────────────────────────────────────────
    app_env: Literal["development", "staging", "production"] = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_reload: bool = True
    app_title: str = "Legal AI Backend"
    app_version: str = "1.0.0"
    app_description: str = "Multi-Agent Legal Analysis System"

    # ── Database ─────────────────────────────────────────────────────────────
    database_url: str = Field(
        default="postgresql+asyncpg://user:password@localhost:5432/legal_ai_db",
        description="Async PostgreSQL DSN",  # USER MUST ADD VALUE IN .env
    )
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_echo: bool = False

    # ── Security ─────────────────────────────────────────────────────────────
    secret_key: str = Field(
        default="change-me-in-production",  # USER MUST ADD VALUE IN .env
        description="JWT signing key",
    )
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # ── Vector DB ────────────────────────────────────────────────────────────
    vector_db_path: str = Field(
        default="./data/vectorstore",  # USER MUST ADD VALUE IN .env
        description="Path for FAISS / ChromaDB persistence",
    )
    vector_db_backend: Literal["faiss", "chroma"] = "faiss"
    vector_embedding_dim: int = 768

    # ── OpenAI ───────────────────────────────────────────────────────────────
    openai_api_key: str = Field(
        default="",  # USER MUST ADD VALUE IN .env
        description="OpenAI API key",
    )
    openai_model: str = "gpt-4o"

    # ── Logging ──────────────────────────────────────────────────────────────
    log_level: str = "INFO"
    log_format: Literal["json", "text"] = "json"

    # ── Agent Tuning ─────────────────────────────────────────────────────────
    agent_timeout_seconds: float = 30.0
    fairness_disparity_threshold: float = 0.15
    risk_score_high_threshold: float = 0.75
    risk_score_medium_threshold: float = 0.45

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        valid = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = v.upper()
        if upper not in valid:
            raise ValueError(f"log_level must be one of {valid}")
        return upper


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton Settings instance."""
    return Settings()


settings: Settings = get_settings()
