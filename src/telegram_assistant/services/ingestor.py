from __future__ import annotations

from datetime import datetime, timezone

from telegram_assistant.config import get_settings, load_policy_config
from telegram_assistant.connectors.base import IncomingMessage, TelegramConnector
from telegram_assistant.db.models import ChatType, Classification, ReplyMode
from telegram_assistant.db.repository import Repository
from telegram_assistant.policy.engine import PolicyEngine, SendDecision
from telegram_assistant.policy.sensitive_patterns import check_sensitive
from telegram_assistant.services.approval_queue import ApprovalQueue, SendGate
from telegram_assistant.services.classifier import MessageClassifier
from telegram_assistant.services.reply_generator import ReplyGenerator, StyleMemoryService
from telegram_assistant.utils.logging import setup_logging

logger = setup_logging()


def _map_chat_type(ct) -> str:
    return ct.value if hasattr(ct, "value") else str(ct)


class MessageIngestor:
    def __init__(
        self,
        connector: TelegramConnector,
        repo: Repository,
        classifier: MessageClassifier,
        reply_generator: ReplyGenerator,
        approval_queue: ApprovalQueue,
        send_gate: SendGate,
        policy_engine: PolicyEngine,
        style_memory: StyleMemoryService,
        on_alert=None,
    ):
        self._connector = connector
        self._repo = repo
        self._classifier = classifier
        self._reply_generator = reply_generator
        self._approval_queue = approval_queue
        self._send_gate = send_gate
        self._policy_engine = policy_engine
        self._style_memory = style_memory
        self._on_alert = on_alert
        self._settings = get_settings()
        self._policy = load_policy_config()
        self._followup_counts: dict[str, int] = {}

    async def process_incoming(self, incoming: IncomingMessage) -> None:
        if incoming.is_outgoing:
            return

        chat_type = _map_chat_type(incoming.chat_type)
        is_personal = chat_type == ChatType.PRIVATE.value
        is_channel = chat_type == ChatType.CHANNEL.value

        defaults = self._policy.get("defaults", {})
        default_mode = ReplyMode(defaults.get("personal_chat_mode", "approve_before_send"))
        if is_channel:
            default_mode = ReplyMode(defaults.get("channel_mode", "draft_only"))
        elif chat_type == ChatType.BOT.value:
            default_mode = ReplyMode(defaults.get("bot_mode", "draft_only"))

        chat = self._repo.get_or_create_chat(
            telegram_chat_id=incoming.telegram_chat_id,
            chat_type=chat_type,
            title=incoming.chat_title,
            username=incoming.username,
            is_personal=is_personal,
            is_monitored_channel=is_channel,
        )
        chat.last_message_at = incoming.received_at
        chat.default_mode = default_mode

        msg = self._repo.save_message(
            chat_id=chat.id,
            telegram_message_id=incoming.telegram_message_id,
            text=incoming.text,
            sender_id=incoming.sender_id,
            sender_name=incoming.sender_name,
            media_type=incoming.media_type,
        )
        if not msg:
            return

        classification, flags, needs_reply = self._classifier.classify(
            incoming.text, incoming.media_type, chat.id
        )
        self._repo.update_message_classification(msg.id, classification, flags, needs_reply)

        policy = self._repo.get_or_create_policy(chat.id, default_mode)
        sensitivity = check_sensitive(incoming.text, incoming.media_type)
        is_known = policy.is_whitelisted or bool(self._repo.get_policy_for_chat(chat.id))
        resolution = self._policy_engine.resolve_mode(
            policy, is_known, sensitivity, default_mode
        )

        self._repo.audit(
            "message_classified",
            chat_id=chat.id,
            message_id=msg.id,
            classification=classification.value,
            mode=resolution.mode.value,
            flags=flags,
        )

        await self._check_alerts(chat.id, msg.id, incoming, classification, flags)

        if not needs_reply or classification == Classification.SPAM:
            return

        draft_obj = self._reply_generator.generate(msg.id, incoming.text or "", chat.id)
        if not draft_obj:
            return

        decision = self._send_gate.check(draft_obj, chat.id, classification, resolution.mode)

        if decision == SendDecision.ALLOW and resolution.mode == ReplyMode.TRUSTED_AUTOPILOT:
            await self._send_reply(
                chat.telegram_chat_id,
                chat.id,
                draft_obj,
                incoming.telegram_message_id,
                was_autopilot=True,
            )
        elif resolution.mode == ReplyMode.DRAFT_ONLY:
            self._repo.audit("draft_only", chat_id=chat.id, draft_id=draft_obj.id)
        else:
            await self._approval_queue.enqueue(
                draft_obj,
                chat.id,
                resolution.mode,
                draft_obj.generated_text,
                incoming.chat_title or incoming.sender_name or "Chat",
            )

    async def _send_reply(
        self,
        telegram_chat_id: str,
        chat_id: int,
        draft,
        reply_to: int,
        was_autopilot: bool,
    ) -> None:
        from telegram_assistant.policy.rate_limiter import RateLimiter

        rate_limiter = RateLimiter(self._repo.db)
        rate_limiter.record_send(chat_id)

        text = self._send_gate.get_final_text(draft)
        result = await self._connector.send_message(telegram_chat_id, text, reply_to=reply_to)
        if result.success:
            self._repo.record_sent_reply(
                chat_id=chat_id,
                draft_id=draft.id,
                final_text=text,
                telegram_sent_message_id=result.telegram_message_id,
                was_autopilot=was_autopilot,
            )
            self._style_memory.record_approved(text, chat_id)
            self._repo.audit(
                "message_sent",
                chat_id=chat_id,
                draft_id=draft.id,
                autopilot=was_autopilot,
            )
        else:
            self._repo.audit("send_failed", chat_id=chat_id, error=result.error)

    async def send_approved_draft(
        self, draft_id: int, telegram_chat_id: str, reply_to: int
    ) -> bool:
        from telegram_assistant.db.models import Draft, Message

        draft = self._repo.db.get(Draft, draft_id)
        if not draft:
            return False
        msg = self._repo.db.get(Message, draft.message_id)
        if not msg:
            return False

        decision = self._send_gate.check(
            draft, msg.chat_id, msg.classification or Classification.NEEDS_MY_ATTENTION, draft.mode_at_generation
        )
        if decision not in (SendDecision.ALLOW,):
            self._repo.audit("send_blocked", draft_id=draft_id, decision=decision.value)
            return False

        await self._send_reply(telegram_chat_id, msg.chat_id, draft, reply_to, was_autopilot=False)
        return True

    async def _check_alerts(self, chat_id, message_id, incoming, classification, flags) -> None:
        if classification == Classification.URGENT and self._on_alert:
            await self._on_alert("urgent", chat_id, message_id, {"text": incoming.text})
        if classification == Classification.SENSITIVE and self._on_alert:
            await self._on_alert("sensitive", chat_id, message_id, {"flags": flags})

        sender_key = f"{incoming.telegram_chat_id}:{incoming.sender_id}"
        self._followup_counts[sender_key] = self._followup_counts.get(sender_key, 0) + 1
        if (
            self._followup_counts[sender_key] >= self._settings.followup_alert_count
            and self._on_alert
        ):
            await self._on_alert(
                "followup",
                chat_id,
                message_id,
                {"count": self._followup_counts[sender_key]},
            )

    async def run(self) -> None:
        logger.info("Message ingestor started")
        async for incoming in self._connector.iter_incoming():
            try:
                await self.process_incoming(incoming)
            except Exception:
                logger.exception("Error processing message")
