from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from telegram_assistant.db.models import (
    Alert,
    ApprovalQueueItem,
    AuditLog,
    Chat,
    Classification,
    ContactPolicy,
    DailySummary,
    Draft,
    DraftStatus,
    Message,
    ReplyMode,
    SentReply,
    StyleMemory,
)


class Repository:
    def __init__(self, db: Session):
        self.db = db

    def get_or_create_chat(
        self,
        telegram_chat_id: str,
        chat_type: str,
        title: str | None = None,
        username: str | None = None,
        is_personal: bool = True,
        is_monitored_channel: bool = False,
    ) -> Chat:
        chat = self.db.scalar(
            select(Chat).where(Chat.telegram_chat_id == telegram_chat_id)
        )
        if chat:
            chat.title = title or chat.title
            chat.username = username or chat.username
            return chat

        chat = Chat(
            telegram_chat_id=telegram_chat_id,
            chat_type=chat_type,
            title=title,
            username=username,
            is_personal=is_personal,
            is_monitored_channel=is_monitored_channel,
        )
        self.db.add(chat)
        self.db.flush()
        return chat

    def get_chat_by_telegram_id(self, telegram_chat_id: str) -> Chat | None:
        return self.db.scalar(select(Chat).where(Chat.telegram_chat_id == telegram_chat_id))

    def get_policy_for_chat(self, chat_id: int) -> ContactPolicy | None:
        return self.db.scalar(select(ContactPolicy).where(ContactPolicy.chat_id == chat_id))

    def get_or_create_policy(self, chat_id: int, mode: ReplyMode) -> ContactPolicy:
        policy = self.get_policy_for_chat(chat_id)
        if policy:
            return policy
        policy = ContactPolicy(chat_id=chat_id, mode=mode)
        self.db.add(policy)
        self.db.flush()
        return policy

    def save_message(
        self,
        chat_id: int,
        telegram_message_id: int,
        text: str | None,
        sender_id: str | None,
        sender_name: str | None,
        media_type: str | None = None,
        is_outgoing: bool = False,
    ) -> Message | None:
        existing = self.db.scalar(
            select(Message).where(
                Message.chat_id == chat_id,
                Message.telegram_message_id == telegram_message_id,
            )
        )
        if existing:
            return None

        msg = Message(
            chat_id=chat_id,
            telegram_message_id=telegram_message_id,
            text=text,
            sender_id=sender_id,
            sender_name=sender_name,
            media_type=media_type,
            is_outgoing=is_outgoing,
        )
        self.db.add(msg)
        self.db.flush()
        return msg

    def update_message_classification(
        self,
        message_id: int,
        classification: Classification,
        sensitivity_flags: list[str],
        needs_reply: bool,
    ) -> None:
        msg = self.db.get(Message, message_id)
        if not msg:
            return
        msg.classification = classification
        msg.sensitivity_flags = sensitivity_flags
        msg.needs_reply = needs_reply
        msg.processed_at = datetime.now(timezone.utc)

    def get_recent_messages(self, chat_id: int, limit: int = 10) -> list[Message]:
        stmt = (
            select(Message)
            .where(Message.chat_id == chat_id)
            .order_by(Message.received_at.desc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())

    def create_draft(
        self,
        message_id: int,
        generated_text: str,
        mode: ReplyMode,
        model_used: str | None = None,
    ) -> Draft:
        draft = Draft(
            message_id=message_id,
            generated_text=generated_text,
            mode_at_generation=mode,
            model_used=model_used,
        )
        self.db.add(draft)
        self.db.flush()
        return draft

    def create_approval_item(self, draft_id: int, chat_id: int) -> ApprovalQueueItem:
        item = ApprovalQueueItem(draft_id=draft_id, chat_id=chat_id)
        self.db.add(item)
        self.db.flush()
        return item

    def get_pending_approvals(self) -> list[ApprovalQueueItem]:
        stmt = (
            select(ApprovalQueueItem)
            .join(Draft)
            .where(Draft.status == DraftStatus.PENDING)
            .where(ApprovalQueueItem.resolved_at.is_(None))
        )
        return list(self.db.scalars(stmt).all())

    def get_approval_by_draft_id(self, draft_id: int) -> ApprovalQueueItem | None:
        return self.db.scalar(
            select(ApprovalQueueItem).where(ApprovalQueueItem.draft_id == draft_id)
        )

    def record_sent_reply(
        self,
        chat_id: int,
        draft_id: int | None,
        final_text: str,
        telegram_sent_message_id: int | None,
        was_autopilot: bool,
    ) -> SentReply:
        reply = SentReply(
            chat_id=chat_id,
            draft_id=draft_id,
            final_text=final_text,
            telegram_sent_message_id=telegram_sent_message_id,
            was_autopilot=was_autopilot,
        )
        self.db.add(reply)
        if draft_id:
            draft = self.db.get(Draft, draft_id)
            if draft:
                draft.status = DraftStatus.SENT
        self.db.flush()
        return reply

    def add_style_memory(
        self, text_hash: str, excerpt: str, chat_id: int | None = None, topic_tag: str | None = None
    ) -> StyleMemory:
        mem = StyleMemory(
            chat_id=chat_id,
            approved_text_hash=text_hash,
            approved_text_excerpt=excerpt,
            topic_tag=topic_tag,
        )
        self.db.add(mem)
        self.db.flush()
        return mem

    def get_style_excerpts(self, limit: int = 10) -> list[str]:
        stmt = select(StyleMemory).order_by(StyleMemory.created_at.desc()).limit(limit)
        return [m.approved_text_excerpt for m in self.db.scalars(stmt).all()]

    def audit(self, event_type: str, actor: str = "system", chat_id: int | None = None, **details) -> None:
        log = AuditLog(
            event_type=event_type,
            actor=actor,
            chat_id=chat_id,
            details_json=details,
        )
        self.db.add(log)

    def create_alert(
        self,
        alert_type: str,
        chat_id: int | None = None,
        message_id: int | None = None,
        **payload,
    ) -> Alert:
        alert = Alert(
            alert_type=alert_type,
            chat_id=chat_id,
            message_id=message_id,
            payload_json=payload,
        )
        self.db.add(alert)
        self.db.flush()
        return alert

    def save_daily_summary(self, summary_date: str, content_fa: str, stats: dict) -> DailySummary:
        existing = self.db.scalar(
            select(DailySummary).where(DailySummary.summary_date == summary_date)
        )
        if existing:
            existing.content_fa = content_fa
            existing.stats_json = stats
            return existing
        summary = DailySummary(summary_date=summary_date, content_fa=content_fa, stats_json=stats)
        self.db.add(summary)
        self.db.flush()
        return summary

    def count_autopilot_sends_today(self, chat_id: int) -> int:
        from datetime import date

        today = date.today()
        stmt = select(SentReply).where(
            SentReply.chat_id == chat_id,
            SentReply.was_autopilot.is_(True),
        )
        count = 0
        for reply in self.db.scalars(stmt).all():
            if reply.sent_at.date() == today:
                count += 1
        return count

    def get_unanswered_messages(self, hours: int) -> list[Message]:
        from datetime import timedelta

        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        stmt = (
            select(Message)
            .where(Message.needs_reply.is_(True))
            .where(Message.is_outgoing.is_(False))
            .where(Message.received_at < cutoff)
        )
        return list(self.db.scalars(stmt).all())

    def get_messages_by_classification(
        self, classification: Classification, since: datetime | None = None
    ) -> list[Message]:
        stmt = select(Message).where(Message.classification == classification)
        if since:
            stmt = stmt.where(Message.received_at >= since)
        return list(self.db.scalars(stmt).all())
