from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from telegram_assistant.config import get_settings, load_policy_config
from telegram_assistant.db.models import RateLimitCounter


class RateLimiter:
    def __init__(self, db: Session):
        self.db = db
        self._settings = get_settings()
        self._policy = load_policy_config()

    def _global_limit(self) -> int:
        return self._policy.get("rate_limits", {}).get(
            "global_sends_per_minute", self._settings.max_sends_per_minute
        )

    def _get_counter(
        self, counter_type: str, chat_id: int | None, window: timedelta
    ) -> RateLimitCounter:
        now = datetime.now(timezone.utc)
        cutoff = now - window
        stmt = (
            select(RateLimitCounter)
            .where(RateLimitCounter.counter_type == counter_type)
            .where(RateLimitCounter.chat_id == chat_id)
            .where(RateLimitCounter.window_start >= cutoff)
            .order_by(RateLimitCounter.window_start.desc())
        )
        counter = self.db.scalar(stmt)
        if counter:
            return counter
        counter = RateLimitCounter(
            chat_id=chat_id,
            counter_type=counter_type,
            count=0,
            window_start=now,
        )
        self.db.add(counter)
        self.db.flush()
        return counter

    def is_global_rate_limited(self) -> bool:
        counter = self._get_counter("global_send", None, timedelta(minutes=1))
        return counter.count >= self._global_limit()

    def is_chat_rate_limited(self, chat_id: int) -> bool:
        per_hour = self._policy.get("rate_limits", {}).get("per_chat_sends_per_hour", 20)
        counter = self._get_counter("chat_send", chat_id, timedelta(hours=1))
        return counter.count >= per_hour

    def record_send(self, chat_id: int) -> None:
        global_counter = self._get_counter("global_send", None, timedelta(minutes=1))
        global_counter.count += 1
        chat_counter = self._get_counter("chat_send", chat_id, timedelta(hours=1))
        chat_counter.count += 1
