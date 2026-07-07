from __future__ import annotations

import re
from dataclasses import dataclass, field

from telegram_assistant.config import load_policy_config
from telegram_assistant.utils.redaction import contains_credentials


@dataclass
class SensitivityMatch:
    is_sensitive: bool = False
    flags: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)


def check_sensitive(text: str | None, media_type: str | None = None) -> SensitivityMatch:
    if not text:
        text = ""
    policy = load_policy_config()
    result = SensitivityMatch()

    categories = policy.get("sensitive_categories", {})
    for category, keywords in categories.items():
        for kw in keywords:
            if kw.lower() in text.lower():
                result.is_sensitive = True
                result.flags.append(category)
                result.reasons.append(f"keyword:{kw}")

    for pattern in policy.get("sensitive_regex", []):
        if re.search(pattern, text):
            result.is_sensitive = True
            result.flags.append("regex_match")
            result.reasons.append(f"regex:{pattern[:30]}")

    if contains_credentials(text):
        result.is_sensitive = True
        result.flags.append("credentials")
        result.reasons.append("credentials_detected")

    if media_type and media_type not in ("MessageMediaWebPage",):
        result.flags.append("has_media")
        if "document" in media_type.lower() or "photo" in media_type.lower():
            result.is_sensitive = True
            result.reasons.append("media_attachment")

    result.flags = list(dict.fromkeys(result.flags))
    return result
