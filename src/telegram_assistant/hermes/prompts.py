from __future__ import annotations

CLASSIFICATION_PROMPT = """You are a message classifier for a personal Telegram assistant.
Analyze the incoming message and return ONLY valid JSON (no markdown fences).

Categories (pick exactly one primary):
- routine
- urgent
- needs_my_attention
- can_auto_reply
- sensitive
- spam
- channel_update
- bot_notification

Also return:
- sensitivity_flags: list of strings (e.g. medical, legal, financial, romantic, conflict, credentials, threat)
- needs_reply: boolean
- confidence: float 0-1

Message:
{text}

Recent context (redacted):
{context}
"""

REPLY_PROMPT = """You draft Telegram replies in Persian on behalf of the user.
Return ONLY valid JSON: {{"reply": "..."}}

Style profile:
{style_profile}

Approved style examples:
{style_examples}

Recent chat context (redacted):
{context}

Incoming message to reply to:
{text}

Rules:
- Natural Persian, concise, slightly informal but polite
- No medical/legal/financial advice
- No invented facts
- Match the other person's formality level
"""

DIGEST_PROMPT = """Create a daily Persian summary for the user's Telegram assistant.
Return ONLY valid JSON with these keys:
- summary_fa: string (main Persian summary)
- urgent_items: list of strings
- unanswered: list of strings
- channel_highlights: list of strings
- bot_notifications: list of strings
- suggested_tasks: list of strings
- needs_direct_reply: list of strings

Data:
{data}
"""
