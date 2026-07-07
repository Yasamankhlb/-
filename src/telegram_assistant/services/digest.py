from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Awaitable, Callable

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from telegram_assistant.config import get_settings, is_kill_switch_active, load_policy_config
from telegram_assistant.connectors.base import TelegramConnector
from telegram_assistant.db.models import Classification
from telegram_assistant.db.repository import Repository
from telegram_assistant.hermes.client import HermesClient
from telegram_assistant.utils.logging import setup_logging

logger = setup_logging()

DigestCallback = Callable[[str], Awaitable[None]]


class DigestScheduler:
    def __init__(
        self,
        hermes: HermesClient,
        connector: TelegramConnector,
        send_digest: DigestCallback | None = None,
    ):
        self._repo = None
        self._hermes = hermes
        self._connector = connector
        self._send_digest = send_digest
        self._settings = get_settings()
        self._policy = load_policy_config()
        self._scheduler = AsyncIOScheduler()

    def start(self) -> None:
        parts = self._settings.digest_cron.split()
        if len(parts) == 5:
            trigger = CronTrigger(
                minute=parts[0],
                hour=parts[1],
                day=parts[2],
                month=parts[3],
                day_of_week=parts[4],
                timezone=self._settings.digest_timezone,
            )
            self._scheduler.add_job(self.run_digest, trigger)
        self._scheduler.start()
        logger.info("Digest scheduler started: %s", self._settings.digest_cron)

    def stop(self) -> None:
        self._scheduler.shutdown(wait=False)

    async def run_digest(self) -> None:
        if is_kill_switch_active():
            logger.info("Kill switch active; skipping digest")
            return

        from telegram_assistant.db.session import get_db

        with get_db() as db:
            repo = Repository(db)
            await self._generate_digest(repo)
    async def _generate_digest(self, repo: Repository) -> None:
        today = date.today().isoformat()
        since = datetime.now(timezone.utc) - timedelta(hours=24)

        urgent = self._repo.get_messages_by_classification(Classification.URGENT, since)
        unanswered = self._repo.get_unanswered_messages(
            self._policy.get("digest", {}).get("unanswered_threshold_hours", 24)
        )
        sensitive = self._repo.get_messages_by_classification(Classification.SENSITIVE, since)
        channel_msgs = self._repo.get_messages_by_classification(
            Classification.CHANNEL_UPDATE, since
        )
        bot_msgs = self._repo.get_messages_by_classification(
            Classification.BOT_NOTIFICATION, since
        )

        channel_updates = []
        monitored = self._settings.monitored_channel_list + self._settings.monitored_bot_list
        if monitored:
            fetched = await self._connector.fetch_channel_updates(monitored, since)
            channel_updates = [m.text or "" for m in fetched if m.text]

        data = {
            "date": today,
            "urgent": [m.text for m in urgent if m.text],
            "unanswered": [m.text for m in unanswered if m.text],
            "sensitive_count": len(sensitive),
            "channel_highlights": [m.text for m in channel_msgs if m.text] + channel_updates,
            "bot_notifications": [m.text for m in bot_msgs if m.text],
            "needs_direct_reply": [m.text for m in unanswered if m.text][:10],
        }

        digest = self._hermes.generate_digest(data)
        content = digest.summary_fa
        if digest.urgent_items:
            content += "\n\nفوری:\n" + "\n".join(f"- {i}" for i in digest.urgent_items)
        if digest.suggested_tasks:
            content += "\n\nکارها:\n" + "\n".join(f"- {t}" for t in digest.suggested_tasks)

        self._repo.save_daily_summary(today, content, data)
        self._repo.audit("digest_generated", date=today)

        if self._send_digest:
            await self._send_digest(content)

        logger.info("Daily digest generated for %s", today)
