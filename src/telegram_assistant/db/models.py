from __future__ import annotations

import enum
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class ReplyMode(str, enum.Enum):
    DRAFT_ONLY = "draft_only"
    APPROVE_BEFORE_SEND = "approve_before_send"
    TRUSTED_AUTOPILOT = "trusted_autopilot"


class ChatType(str, enum.Enum):
    PRIVATE = "private"
    GROUP = "group"
    CHANNEL = "channel"
    BOT = "bot"


class Classification(str, enum.Enum):
    ROUTINE = "routine"
    URGENT = "urgent"
    NEEDS_MY_ATTENTION = "needs_my_attention"
    CAN_AUTO_REPLY = "can_auto_reply"
    SENSITIVE = "sensitive"
    SPAM = "spam"
    CHANNEL_UPDATE = "channel_update"
    BOT_NOTIFICATION = "bot_notification"


class DraftStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    SENT = "sent"
    EXPIRED = "expired"


class ApprovalResolution(str, enum.Enum):
    APPROVE = "approve"
    EDIT = "edit"
    REJECT = "reject"
    TIMEOUT = "timeout"
    SNOOZE = "snooze"


class Chat(Base):
    __tablename__ = "chats"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_chat_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    chat_type: Mapped[ChatType] = mapped_column(Enum(ChatType), default=ChatType.PRIVATE)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    username: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_personal: Mapped[bool] = mapped_column(Boolean, default=True)
    is_monitored_channel: Mapped[bool] = mapped_column(Boolean, default=False)
    default_mode: Mapped[ReplyMode] = mapped_column(
        Enum(ReplyMode), default=ReplyMode.APPROVE_BEFORE_SEND
    )
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    unread_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    policy: Mapped["ContactPolicy | None"] = relationship(back_populates="chat", uselist=False)
    messages: Mapped[list["Message"]] = relationship(back_populates="chat")


class ContactPolicy(Base):
    __tablename__ = "contact_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("chats.id"), unique=True)
    mode: Mapped[ReplyMode] = mapped_column(Enum(ReplyMode), default=ReplyMode.APPROVE_BEFORE_SEND)
    is_whitelisted: Mapped[bool] = mapped_column(Boolean, default=False)
    max_auto_replies_per_day: Mapped[int] = mapped_column(Integer, default=5)
    allowed_topics: Mapped[list[str]] = mapped_column(JSON, default=list)
    quiet_hours_start: Mapped[str | None] = mapped_column(String(8), nullable=True)
    quiet_hours_end: Mapped[str | None] = mapped_column(String(8), nullable=True)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Tehran")
    escalation_keywords: Mapped[list[str]] = mapped_column(JSON, default=list)
    blocked: Mapped[bool] = mapped_column(Boolean, default=False)

    chat: Mapped["Chat"] = relationship(back_populates="policy")


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        UniqueConstraint("chat_id", "telegram_message_id", name="uq_chat_telegram_msg"),
        Index("ix_messages_classification_needs_reply", "classification", "needs_reply"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("chats.id"), index=True)
    telegram_message_id: Mapped[int] = mapped_column(Integer)
    sender_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sender_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    media_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_outgoing: Mapped[bool] = mapped_column(Boolean, default=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    classification: Mapped[Classification | None] = mapped_column(Enum(Classification), nullable=True)
    sensitivity_flags: Mapped[list[str]] = mapped_column(JSON, default=list)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    needs_reply: Mapped[bool] = mapped_column(Boolean, default=False)

    chat: Mapped["Chat"] = relationship(back_populates="messages")
    chat: Mapped["Chat"] = relationship(back_populates="messages")
    drafts: Mapped[list["Draft"]] = relationship(back_populates="message")


class Draft(Base):
    __tablename__ = "drafts"
    __table_args__ = (Index("ix_drafts_status", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id"), index=True)
    generated_text: Mapped[str] = mapped_column(Text)
    edited_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[DraftStatus] = mapped_column(Enum(DraftStatus), default=DraftStatus.PENDING)
    mode_at_generation: Mapped[ReplyMode] = mapped_column(Enum(ReplyMode))
    model_used: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    message: Mapped["Message"] = relationship(back_populates="drafts")
    approval: Mapped["ApprovalQueueItem | None"] = relationship(back_populates="draft", uselist=False)


class ApprovalQueueItem(Base):
    __tablename__ = "approval_queue"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    draft_id: Mapped[int] = mapped_column(ForeignKey("drafts.id"), unique=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("chats.id"), index=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution: Mapped[ApprovalResolution | None] = mapped_column(Enum(ApprovalResolution), nullable=True)
    control_message_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    draft: Mapped["Draft"] = relationship(back_populates="approval")


class SentReply(Base):
    __tablename__ = "sent_replies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    draft_id: Mapped[int | None] = mapped_column(ForeignKey("drafts.id"), nullable=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("chats.id"), index=True)
    final_text: Mapped[str] = mapped_column(Text)
    telegram_sent_message_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    was_autopilot: Mapped[bool] = mapped_column(Boolean, default=False)


class StyleMemory(Base):
    __tablename__ = "style_memory"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chat_id: Mapped[int | None] = mapped_column(ForeignKey("chats.id"), nullable=True)
    approved_text_hash: Mapped[str] = mapped_column(String(64), index=True)
    approved_text_excerpt: Mapped[str] = mapped_column(String(256))
    topic_tag: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DailySummary(Base):
    __tablename__ = "daily_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    summary_date: Mapped[str] = mapped_column(String(10), unique=True)
    content_fa: Mapped[str] = mapped_column(Text)
    stats_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    alert_type: Mapped[str] = mapped_column(String(64), index=True)
    chat_id: Mapped[int | None] = mapped_column(ForeignKey("chats.id"), nullable=True)
    message_id: Mapped[int | None] = mapped_column(ForeignKey("messages.id"), nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_created_at", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    actor: Mapped[str] = mapped_column(String(64), default="system")
    chat_id: Mapped[int | None] = mapped_column(ForeignKey("chats.id"), nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RateLimitCounter(Base):
    __tablename__ = "rate_limit_counters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chat_id: Mapped[int | None] = mapped_column(ForeignKey("chats.id"), nullable=True)
    counter_type: Mapped[str] = mapped_column(String(64))
    count: Mapped[int] = mapped_column(Integer, default=0)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
