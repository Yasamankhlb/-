from __future__ import annotations

import re


PHONE_RE = re.compile(r"\+?\d[\d\s\-]{8,}\d")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+\.\w+")
CARD_RE = re.compile(r"\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b")
OTP_RE = re.compile(r"\b\d{4,8}\b")


def redact_text(text: str, max_length: int = 500) -> str:
    if not text:
        return ""
    redacted = PHONE_RE.sub("[PHONE]", text)
    redacted = EMAIL_RE.sub("[EMAIL]", redacted)
    redacted = CARD_RE.sub("[CARD]", redacted)
    if len(redacted) > max_length:
        return redacted[: max_length - 3] + "..."
    return redacted


def excerpt_for_memory(text: str, max_length: int = 120) -> str:
    cleaned = redact_text(text, max_length=max_length)
    return cleaned.strip()


def contains_credentials(text: str) -> bool:
    lower = text.lower()
    keywords = ("password", "otp", "رمز", "کد تایید", "cvv")
    if any(k in lower for k in keywords):
        return True
    return bool(CARD_RE.search(text) or OTP_RE.search(text))
