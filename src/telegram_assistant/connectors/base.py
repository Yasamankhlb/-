from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import AsyncIterator, Protocol


class ChatType(str, Enum):
    PRIVATE = "private"
    GROUP = "group"
    CHANNEL = "channel"
    BOT = "bot"


@dataclass
class IncomingMessage:
    telegram_chat_id: str
    telegram_message_id: int
    text: str | None
    sender_id: str | None
    sender_name: str | None
    chat_type: ChatType
    chat_title: str | None = None
    username: str | None = None
    media_type: str | None = None
    is_outgoing: bool = False
    received_at: datetime = field(default_factory=datetime.utcnow)
    reply_to_message_id: int | None = None


@dataclass
class SendResult:
    success: bool
    telegram_message_id: int | None = None
    error: str | None = None


class TelegramConnector(Protocol):
    async def start(self) -> None: ...

    async def stop(self) -> None: ...

    async def iter_incoming(self) -> AsyncIterator[IncomingMessage]: ...

    async def send_message(
        self, chat_id: str, text: str, reply_to: int | None = None
    ) -> SendResult: ...

    async def fetch_channel_updates(
        self, chat_ids: list[str], since: datetime
    ) -> list[IncomingMessage]: ...
