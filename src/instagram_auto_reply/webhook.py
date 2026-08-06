from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Iterator

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IncomingDM:
    sender_id: str
    recipient_id: str
    mid: str | None
    text: str | None
    is_echo: bool


def iter_incoming_dms(payload: dict[str, Any]) -> Iterator[IncomingDM]:
    """Yield inbound Instagram DMs from a Meta webhook payload.

    Skips echo events (messages our own account/page sent) so we never
    auto-reply to ourselves and create a loop.
    """
    obj = payload.get("object")
    if obj not in ("instagram", "page"):
        logger.debug("Ignoring webhook object=%s", obj)
        return

    for entry in payload.get("entry") or []:
        messaging = entry.get("messaging") or []
        # Some Instagram payloads nest under entry[].messaging;
        # Messenger-style page payloads look the same.
        for event in messaging:
            message = event.get("message") or {}
            sender = (event.get("sender") or {}).get("id")
            recipient = (event.get("recipient") or {}).get("id")
            if not sender or not recipient:
                continue
            is_echo = bool(message.get("is_echo"))
            yield IncomingDM(
                sender_id=str(sender),
                recipient_id=str(recipient),
                mid=message.get("mid"),
                text=message.get("text"),
                is_echo=is_echo,
            )


def should_auto_reply(dm: IncomingDM) -> bool:
    """Decide whether this inbound event warrants an auto-reply."""
    if dm.is_echo:
        return False
    # Meta sometimes delivers delivery/read receipts without a message body;
    # only reply when there is an actual message object with text or media mid.
    if not dm.mid and not dm.text:
        return False
    return True
