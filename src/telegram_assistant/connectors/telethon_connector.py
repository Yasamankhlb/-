from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import AsyncIterator

from telethon import TelegramClient, events
from telethon.sessions import StringSession

from telegram_assistant.config import get_settings
from telegram_assistant.connectors.base import ChatType, IncomingMessage, SendResult
from telegram_assistant.utils.logging import setup_logging

logger = setup_logging()


def _map_chat_type(entity) -> ChatType:
    if getattr(entity, "bot", False):
        return ChatType.BOT
    if getattr(entity, "broadcast", False):
        return ChatType.CHANNEL
    if getattr(entity, "megagroup", False) or getattr(entity, "gigagroup", False):
        return ChatType.GROUP
    if hasattr(entity, "participants_count"):
        return ChatType.GROUP
    return ChatType.PRIVATE


class TelethonConnector:
    def __init__(self) -> None:
        settings = get_settings()
        self._api_id = settings.telegram_api_id
        self._api_hash = settings.telegram_api_hash
        self._session_string = settings.telegram_session_string
        self._client: TelegramClient | None = None
        self._queue: asyncio.Queue[IncomingMessage] = asyncio.Queue()
        self._handler = None

    async def start(self) -> None:
        if not self._api_id or not self._api_hash:
            raise ValueError("TELEGRAM_API_ID and TELEGRAM_API_HASH are required")
        if not self._session_string:
            raise ValueError(
                "TELEGRAM_SESSION_STRING is required. Run: python scripts/login_telegram.py"
            )

        self._client = TelegramClient(
            StringSession(self._session_string),
            self._api_id,
            self._api_hash,
        )
        await self._client.connect()
        if not await self._client.is_user_authorized():
            raise ValueError("Telegram session is not authorized")

        @self._client.on(events.NewMessage(incoming=True))
        async def handler(event):  # noqa: ANN001
            try:
                msg = await self._to_incoming(event)
                await self._queue.put(msg)
            except Exception:
                logger.exception("Failed to process incoming message")

        self._handler = handler
        logger.info("Telethon connector started")

    async def stop(self) -> None:
        if self._client:
            await self._client.disconnect()
            self._client = None
        logger.info("Telethon connector stopped")

    async def iter_incoming(self) -> AsyncIterator[IncomingMessage]:
        while True:
            msg = await self._queue.get()
            yield msg

    async def send_message(
        self, chat_id: str, text: str, reply_to: int | None = None
    ) -> SendResult:
        if not self._client:
            return SendResult(success=False, error="Client not started")
        try:
            entity = await self._client.get_entity(int(chat_id))
            sent = await self._client.send_message(entity, text, reply_to=reply_to)
            return SendResult(success=True, telegram_message_id=sent.id)
        except Exception as exc:
            logger.exception("Failed to send message to %s", chat_id)
            return SendResult(success=False, error=str(exc))

    async def fetch_channel_updates(
        self, chat_ids: list[str], since: datetime
    ) -> list[IncomingMessage]:
        if not self._client:
            return []
        results: list[IncomingMessage] = []
        for chat_id in chat_ids:
            try:
                entity = await self._client.get_entity(chat_id)
                async for message in self._client.iter_messages(entity, offset_date=since):
                    if message.date and message.date.replace(tzinfo=timezone.utc) < since:
                        break
                    if not message.text and not message.media:
                        continue
                    media_type = None
                    if message.media:
                        media_type = type(message.media).__name__
                    results.append(
                        IncomingMessage(
                            telegram_chat_id=str(entity.id),
                            telegram_message_id=message.id,
                            text=message.text,
                            sender_id=str(message.sender_id) if message.sender_id else None,
                            sender_name=None,
                            chat_type=_map_chat_type(entity),
                            chat_title=getattr(entity, "title", None) or getattr(entity, "first_name", None),
                            username=getattr(entity, "username", None),
                            media_type=media_type,
                            is_outgoing=message.out,
                            received_at=message.date or datetime.now(timezone.utc),
                        )
                    )
            except Exception:
                logger.exception("Failed to fetch updates for %s", chat_id)
        return results

    async def _to_incoming(self, event) -> IncomingMessage:  # noqa: ANN001
        chat = await event.get_chat()
        sender = await event.get_sender()
        media_type = None
        if event.message.media:
            media_type = type(event.message.media).__name__

        return IncomingMessage(
            telegram_chat_id=str(event.chat_id),
            telegram_message_id=event.message.id,
            text=event.message.text,
            sender_id=str(sender.id) if sender else None,
            sender_name=getattr(sender, "first_name", None) or getattr(sender, "title", None),
            chat_type=_map_chat_type(chat),
            chat_title=getattr(chat, "title", None) or getattr(chat, "first_name", None),
            username=getattr(chat, "username", None),
            media_type=media_type,
            is_outgoing=event.message.out,
            received_at=event.message.date or datetime.now(timezone.utc),
            reply_to_message_id=event.message.reply_to_msg_id,
        )
