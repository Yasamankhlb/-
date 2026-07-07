from __future__ import annotations

from datetime import datetime, timezone
from typing import Awaitable, Callable

from telegram_assistant.config import get_settings
from telegram_assistant.db.repository import Repository

AlertCallback = Callable[[str, str], Awaitable[None]]


class Alerter:
    def __init__(self, repo: Repository, send_alert: AlertCallback | None = None):
        self._repo = repo
        self._send_alert = send_alert
        self._settings = get_settings()

    async def alert(
        self,
        alert_type: str,
        chat_id: int | None,
        message_id: int | None,
        payload: dict,
    ) -> None:
        alert = self._repo.create_alert(
            alert_type=alert_type,
            chat_id=chat_id,
            message_id=message_id,
            **payload,
        )
        alert.sent_at = datetime.now(timezone.utc)

        if self._send_alert:
            text = self._format_alert(alert_type, payload)
            await self._send_alert(alert_type, text)

        self._repo.audit("alert_sent", alert_type=alert_type, chat_id=chat_id)

    async def check_stale_unanswered(self) -> None:
        messages = self._repo.get_unanswered_messages(self._settings.unanswered_alert_hours)
        for msg in messages:
            await self.alert(
                "stale_unanswered",
                msg.chat_id,
                msg.id,
                {"hours": self._settings.unanswered_alert_hours, "text": msg.text},
            )

    def _format_alert(self, alert_type: str, payload: dict) -> str:
        labels = {
            "urgent": "🚨 پیام فوری",
            "sensitive": "⚠️ پیام حساس",
            "followup": "🔁 پیگیری مکرر",
            "stale_unanswered": "⏰ بدون پاسخ",
            "channel_highlight": "📢 خبر مهم کانال",
        }
        header = labels.get(alert_type, f"Alert: {alert_type}")
        body = payload.get("text", "") or str(payload)
        return f"{header}\n{body[:500]}"
