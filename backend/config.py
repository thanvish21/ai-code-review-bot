"""Application settings loaded from environment / .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # GitHub App
    github_app_id: str = Field(default="0")
    github_app_private_key_path: str = Field(default="./github-app.private-key.pem")
    github_webhook_secret: str = Field(default="")
    github_api_base: str = "https://api.github.com"

    # Anthropic
    anthropic_api_key: str = Field(default="")
    claude_model: str = "claude-opus-4-8"
    claude_max_tokens: int = 4096

    # Infra
    database_url: str = "sqlite:///./review.sqlite3"
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # Behaviour
    max_files_per_review: int = 40
    max_file_additions: int = 1500
    ignore_globs: str = "*.lock,*.min.js,*.svg,package-lock.json,yarn.lock,*.snap"
    post_clean_reviews: bool = True
    dashboard_origin: str = "http://localhost:5173"
    log_level: str = "INFO"

    @property
    def ignore_glob_list(self) -> list[str]:
        return [g.strip() for g in self.ignore_globs.split(",") if g.strip()]

    def load_private_key(self) -> str:
        """Read the GitHub App private key PEM from disk."""
        path = Path(self.github_app_private_key_path)
        if not path.exists():
            raise FileNotFoundError(
                f"GitHub App private key not found at {path}. "
                "Set GITHUB_APP_PRIVATE_KEY_PATH."
            )
        return path.read_text()


@lru_cache
def get_settings() -> Settings:
    return Settings()
