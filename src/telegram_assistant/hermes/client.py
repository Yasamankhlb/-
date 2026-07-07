from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from telegram_assistant.config import get_settings, load_style_profile
from telegram_assistant.hermes.prompts import CLASSIFICATION_PROMPT, DIGEST_PROMPT, REPLY_PROMPT
from telegram_assistant.utils.logging import setup_logging

logger = setup_logging()


class ClassificationResult(BaseModel):
    category: str
    sensitivity_flags: list[str] = Field(default_factory=list)
    needs_reply: bool = False
    confidence: float = 0.5


class ReplyResult(BaseModel):
    reply: str


class DigestResult(BaseModel):
    summary_fa: str
    urgent_items: list[str] = Field(default_factory=list)
    unanswered: list[str] = Field(default_factory=list)
    channel_highlights: list[str] = Field(default_factory=list)
    bot_notifications: list[str] = Field(default_factory=list)
    suggested_tasks: list[str] = Field(default_factory=list)
    needs_direct_reply: list[str] = Field(default_factory=list)


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if fence:
        text = fence.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        text = text[start : end + 1]
    return json.loads(text)


class HermesClient:
    """Wrapper around Hermes AIAgent with safe defaults."""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._agent = None

    def _get_agent(self):
        if self._agent is not None:
            return self._agent
        try:
            from run_agent import AIAgent
        except ImportError:
            logger.warning("hermes-agent not installed; using mock responses")
            return None

        kwargs: dict[str, Any] = {
            "model": self._settings.hermes_model,
            "quiet_mode": True,
            "skip_memory": True,
            "disabled_toolsets": ["terminal", "browser", "mcp"],
        }
        if self._settings.hermes_base_url:
            kwargs["base_url"] = self._settings.hermes_base_url
        self._agent = AIAgent(**kwargs)
        return self._agent

    def _chat(self, prompt: str) -> str:
        agent = self._get_agent()
        if agent is None:
            return "{}"
        try:
            return agent.chat(prompt)
        except Exception:
            logger.exception("Hermes chat failed")
            return "{}"

    def classify(self, text: str, context: str = "") -> ClassificationResult:
        prompt = CLASSIFICATION_PROMPT.format(text=text or "", context=context or "(none)")
        raw = self._chat(prompt)
        try:
            data = _extract_json(raw)
            return ClassificationResult(**data)
        except (json.JSONDecodeError, ValidationError):
            logger.warning("Classification parse failed, using fallback")
            return ClassificationResult(
                category="needs_my_attention",
                needs_reply=True,
                confidence=0.0,
            )

    def generate_reply(
        self, text: str, context: str = "", style_examples: list[str] | None = None
    ) -> ReplyResult:
        prompt = REPLY_PROMPT.format(
            style_profile=load_style_profile(),
            style_examples="\n".join(f"- {e}" for e in (style_examples or [])),
            context=context or "(none)",
            text=text or "",
        )
        raw = self._chat(prompt)
        try:
            data = _extract_json(raw)
            return ReplyResult(**data)
        except (json.JSONDecodeError, ValidationError):
            return ReplyResult(reply="متوجه شدم. بررسی می‌کنم و خبر می‌دم.")

    def generate_digest(self, data: dict[str, Any]) -> DigestResult:
        prompt = DIGEST_PROMPT.format(data=json.dumps(data, ensure_ascii=False, indent=2))
        raw = self._chat(prompt)
        try:
            parsed = _extract_json(raw)
            return DigestResult(**parsed)
        except (json.JSONDecodeError, ValidationError):
            return DigestResult(
                summary_fa="خلاصه روزانه در دسترس نیست.",
                urgent_items=[],
                unanswered=[],
            )
