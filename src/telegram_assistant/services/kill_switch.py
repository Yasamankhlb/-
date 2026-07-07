from __future__ import annotations

from pathlib import Path

from telegram_assistant.config import load_policy_config


def activate_kill_switch() -> None:
    policy = load_policy_config()
    path = Path(policy.get("kill_switch", {}).get("file_path", "data/kill.switch"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch()


def deactivate_kill_switch() -> None:
    policy = load_policy_config()
    path = Path(policy.get("kill_switch", {}).get("file_path", "data/kill.switch"))
    if path.exists():
        path.unlink()
