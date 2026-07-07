from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openrouter_api_key: str = ""
    hermes_model: str = "anthropic/claude-sonnet-4"
    hermes_base_url: str = ""

    telegram_api_id: int = 0
    telegram_api_hash: str = ""
    telegram_session_string: str = ""

    control_bot_token: str = ""
    operator_telegram_user_id: int = 0

    database_url: str = "sqlite:///./data/assistant.db"

    digest_cron: str = "0 8 * * *"
    digest_timezone: str = "Asia/Tehran"

    kill_switch: bool = False
    max_sends_per_minute: int = 10
    unanswered_alert_hours: int = 24
    followup_alert_count: int = 3

    log_level: str = "INFO"
    log_json: bool = False

    monitored_channels: str = ""
    monitored_bots: str = ""

    policy_config_path: Path = Field(default=ROOT_DIR / "policy_config.yaml")
    style_profile_path: Path = Field(default=ROOT_DIR / "style_profile.md")

    @property
    def monitored_channel_list(self) -> list[str]:
        if not self.monitored_channels.strip():
            return []
        return [c.strip() for c in self.monitored_channels.split(",") if c.strip()]

    @property
    def monitored_bot_list(self) -> list[str]:
        if not self.monitored_bots.strip():
            return []
        return [b.strip() for b in self.monitored_bots.split(",") if b.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


def load_policy_config(path: Path | None = None) -> dict[str, Any]:
    config_path = path or get_settings().policy_config_path
    if not config_path.exists():
        return {}
    with config_path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_style_profile(path: Path | None = None) -> str:
    profile_path = path or get_settings().style_profile_path
    if not profile_path.exists():
        return ""
    return profile_path.read_text(encoding="utf-8")


def is_kill_switch_active() -> bool:
    settings = get_settings()
    if settings.kill_switch or os.getenv("KILL_SWITCH", "").lower() in ("1", "true", "yes"):
        return True
    policy = load_policy_config()
    kill_path = policy.get("kill_switch", {}).get("file_path", "data/kill.switch")
    return Path(kill_path).exists()
