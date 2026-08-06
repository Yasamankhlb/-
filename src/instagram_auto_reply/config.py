from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    meta_app_id: str = ""
    meta_app_secret: str = ""
    page_access_token: str = ""
    page_id: str = ""
    verify_token: str = "change-me"
    auto_reply_text: str = "سلام؛ به زودی به شما جواب خواهم داد"
    graph_api_version: str = "v21.0"
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
