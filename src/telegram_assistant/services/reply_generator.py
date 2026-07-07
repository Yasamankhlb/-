from __future__ import annotations

import hashlib

from telegram_assistant.db.models import ReplyMode
from telegram_assistant.db.repository import Repository
from telegram_assistant.hermes.client import HermesClient
from telegram_assistant.utils.redaction import excerpt_for_memory, redact_text


class StyleMemoryService:
    def __init__(self, repo: Repository):
        self._repo = repo

    def get_examples(self, limit: int = 8) -> list[str]:
        return self._repo.get_style_excerpts(limit)

    def record_approved(self, text: str, chat_id: int | None = None) -> None:
        excerpt = excerpt_for_memory(text)
        if not excerpt:
            return
        text_hash = hashlib.sha256(text.encode()).hexdigest()
        self._repo.add_style_memory(text_hash, excerpt, chat_id=chat_id)


class ReplyGenerator:
    def __init__(self, hermes: HermesClient, repo: Repository, style_memory: StyleMemoryService):
        self._hermes = hermes
        self._repo = repo
        self._style_memory = style_memory

    def generate(self, message_id: int, text: str, chat_id: int, mode: ReplyMode | None = None):
        recent = self._repo.get_recent_messages(chat_id, limit=8)
        context = "\n".join(
            f"{m.sender_name or 'user'}: {redact_text(m.text or '')}"
            for m in reversed(recent)
            if m.text
        )
        examples = self._style_memory.get_examples()
        result = self._hermes.generate_reply(text, context, examples)
        draft = self._repo.create_draft(
            message_id=message_id,
            generated_text=result.reply,
            mode=mode or ReplyMode.APPROVE_BEFORE_SEND,
            model_used=None,
        )
        return draft
