"""Application settings, read from environment variables / a .env file.

Nothing secret is hard-coded here. Copy .env.example to .env and edit it.
"""
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- General -----------------------------------------------------------
    app_env: Literal["development", "test", "production"] = "development"
    # SQLite for local development. For PostgreSQL use e.g.
    # postgresql+psycopg://user:password@localhost:5432/trustguard
    database_url: str = "sqlite:///./trustguard.db"
    upload_dir: Path = Path("uploads")
    # Comma-separated list of allowed browser origins (the Next.js frontend).
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # --- Uploads (the frontend enforces 10 MB / 10 files per field too) -----
    max_file_bytes: int = 10 * 1024 * 1024
    max_files_per_field: int = 10
    max_request_bytes: int = 100 * 1024 * 1024
    # Longest text sent to the AI engine per document (flagged "truncated").
    max_text_chars_per_document: int = 200_000

    # --- AI engine -----------------------------------------------------------
    # external = call the teammate's engine over HTTP
    # mock     = clearly labelled DEMO adapter, development only
    # disabled = never call an engine (analysis returns HTTP 503)
    ai_engine_mode: Literal["external", "mock", "disabled", "local_fixture"] = "external"
    ai_engine_url: str = ""
    ai_engine_api_key: str = ""
    ai_engine_timeout: float = 60.0
    ai_engine_health_timeout: float = 5.0
    # PROPOSED paths: change them to whatever the AI developer exposes.
    ai_engine_analyze_path: str = "/analyze"
    ai_engine_health_path: str = "/health"
    # How the API key is sent: "<header>: <scheme> <key>". Use an empty scheme
    # for a raw key, e.g. AI_ENGINE_AUTH_HEADER=X-API-Key, AI_ENGINE_AUTH_SCHEME=
    ai_engine_auth_header: str = "Authorization"
    ai_engine_auth_scheme: str = "Bearer"
    # Dot-path to the analysis object if the engine wraps it, e.g. "result".
    ai_engine_response_path: str = ""
    # The customer's name is personal data; only send it if the engine needs it.
    ai_engine_send_customer_name: bool = False
    # Reject AI results whose evidenceId references point at missing evidence.
    ai_engine_strict_evidence_refs: bool = True

    @model_validator(mode="after")
    def _no_mock_in_production(self) -> "Settings":
        if self.app_env == "production" and self.ai_engine_mode in ("mock", "local_fixture"):
            raise ValueError("Demo AI modes are not allowed when APP_ENV=production.")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]
