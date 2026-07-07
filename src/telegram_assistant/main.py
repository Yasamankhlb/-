from __future__ import annotations

import asyncio

from telegram_assistant.config import get_settings
from telegram_assistant.connectors.telethon_connector import TelethonConnector
from telegram_assistant.control.bot import ControlBot
from telegram_assistant.db.repository import Repository
from telegram_assistant.db.session import get_db, init_session_factory
from telegram_assistant.hermes.client import HermesClient
from telegram_assistant.policy.engine import PolicyEngine
from telegram_assistant.policy.rate_limiter import RateLimiter
from telegram_assistant.services.alerter import Alerter
from telegram_assistant.services.approval_queue import ApprovalQueue, SendGate
from telegram_assistant.services.classifier import MessageClassifier
from telegram_assistant.services.digest import DigestScheduler
from telegram_assistant.services.ingestor import MessageIngestor
from telegram_assistant.services.reply_generator import ReplyGenerator, StyleMemoryService
from telegram_assistant.utils.logging import setup_logging

logger = setup_logging()


class AssistantApp:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._connector = TelethonConnector()
        self._hermes = HermesClient()
        self._control_bot: ControlBot | None = None
        self._digest: DigestScheduler | None = None
        self._ingestor: MessageIngestor | None = None

    def _build_services(self, repo: Repository):
        rate_limiter = RateLimiter(repo.db)
        policy_engine = PolicyEngine(rate_limiter)
        policy_engine.apply_whitelist_from_config(repo)
        style_memory = StyleMemoryService(repo)
        classifier = MessageClassifier(self._hermes, repo)
        reply_gen = ReplyGenerator(self._hermes, repo, style_memory)
        approval_queue = ApprovalQueue(repo, policy_engine)
        send_gate = SendGate(repo, policy_engine)
        alerter = Alerter(repo, send_alert=lambda t, text: self._send_alert(text))
        ingestor = MessageIngestor(
            connector=self._connector,
            repo=repo,
            classifier=classifier,
            reply_generator=reply_gen,
            approval_queue=approval_queue,
            send_gate=send_gate,
            policy_engine=policy_engine,
            style_memory=style_memory,
            on_alert=alerter.alert,
        )
        self._ingestor = ingestor
        return ingestor, approval_queue, policy_engine, repo

    async def _send_approved_draft(self, draft_id: int) -> bool:
        with get_db() as db:
            repo = Repository(db)
            ingestor, _, _, _ = self._build_services(repo)
            from telegram_assistant.db.models import Draft, Message

            draft = db.get(Draft, draft_id)
            if not draft:
                return False
            msg = db.get(Message, draft.message_id)
            if not msg:
                return False
            chat = msg.chat
            return await ingestor.send_approved_draft(
                draft_id, chat.telegram_chat_id, msg.telegram_message_id
            )

    async def start(self) -> None:
        init_session_factory()

        with get_db() as db:
            repo = Repository(db)
            ingestor, approval_queue, policy_engine, _ = self._build_services(repo)
            self._control_bot = ControlBot(
                policy_engine,
                send_approved=self._send_approved_draft,
            )
            approval_queue.set_notify_callback(self._control_bot.notify_approval)
            self._digest = DigestScheduler(
                hermes=self._hermes,
                connector=self._connector,
                send_digest=self._send_digest,
            )

        await self._connector.start()
        self._digest.start()

        control_app = self._control_bot.build_app()
        await control_app.initialize()
        await control_app.start()
        await control_app.updater.start_polling()

        logger.info("Assistant started")

        async for incoming in self._connector.iter_incoming():
            try:
                with get_db() as db:
                    repo = Repository(db)
                    ingestor, _, _, _ = self._build_services(repo)
                    ingestor._on_alert = Alerter(
                        repo, send_alert=lambda t, text: self._send_alert(text)
                    ).alert
                    await ingestor.process_incoming(incoming)
            except Exception:
                logger.exception("Error processing message")

    async def _send_alert(self, text: str) -> None:
        if self._control_bot:
            await self._control_bot.send_to_operator(text)

    async def _send_digest(self, text: str) -> None:
        header = "📋 خلاصه روزانه\n\n"
        if self._control_bot:
            await self._control_bot.send_to_operator(header + text)


def main() -> None:
    app = AssistantApp()
    try:
        asyncio.run(app.start())
    except KeyboardInterrupt:
        logger.info("Shutting down")


if __name__ == "__main__":
    main()
