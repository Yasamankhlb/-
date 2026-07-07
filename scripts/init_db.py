#!/usr/bin/env python3
"""Initialize the assistant database."""

from pathlib import Path

from telegram_assistant.db.session import create_tables, init_session_factory
from telegram_assistant.config import get_settings


def main() -> None:
    settings = get_settings()
    if settings.database_url.startswith("sqlite"):
        db_path = settings.database_url.replace("sqlite:///", "")
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    init_session_factory()
    create_tables()
    print(f"Database initialized at {settings.database_url}")


if __name__ == "__main__":
    main()
