from __future__ import annotations

from telegram_assistant.db.models import Classification
from telegram_assistant.db.repository import Repository
from telegram_assistant.hermes.client import HermesClient
from telegram_assistant.policy.sensitive_patterns import check_sensitive
from telegram_assistant.utils.redaction import redact_text


CATEGORY_MAP = {
    "routine": Classification.ROUTINE,
    "urgent": Classification.URGENT,
    "needs_my_attention": Classification.NEEDS_MY_ATTENTION,
    "can_auto_reply": Classification.CAN_AUTO_REPLY,
    "sensitive": Classification.SENSITIVE,
    "spam": Classification.SPAM,
    "channel_update": Classification.CHANNEL_UPDATE,
    "bot_notification": Classification.BOT_NOTIFICATION,
}


class MessageClassifier:
    def __init__(self, hermes: HermesClient, repo: Repository):
        self._hermes = hermes
        self._repo = repo

    def classify(
        self, text: str | None, media_type: str | None, chat_id: int
    ) -> tuple[Classification, list[str], bool]:
        sensitivity = check_sensitive(text, media_type)
        recent = self._repo.get_recent_messages(chat_id, limit=5)
        context = "\n".join(redact_text(m.text or "") for m in reversed(recent) if m.text)

        llm_result = self._hermes.classify(text or "", context)
        category = CATEGORY_MAP.get(llm_result.category, Classification.NEEDS_MY_ATTENTION)
        flags = list(llm_result.sensitivity_flags)
        needs_reply = llm_result.needs_reply

        if sensitivity.is_sensitive:
            category = Classification.SENSITIVE
            flags = list(dict.fromkeys(flags + sensitivity.flags))

        if category == Classification.SPAM:
            needs_reply = False

        return category, flags, needs_reply
