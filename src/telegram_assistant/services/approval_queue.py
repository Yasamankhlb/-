from __future__ import annotations

from datetime import datetime, timezone
from typing import Awaitable, Callable

from telegram_assistant.db.models import ApprovalResolution, Draft, DraftStatus, ReplyMode
from telegram_assistant.db.repository import Repository
from telegram_assistant.policy.engine import PolicyEngine, SendDecision


NotifyCallback = Callable[[Draft, int, str, str], Awaitable[int | None]]


class ApprovalQueue:
    def __init__(self, repo: Repository, policy_engine: PolicyEngine):
        self._repo = repo
        self._policy = policy_engine
        self._notify: NotifyCallback | None = None

    def set_notify_callback(self, callback: NotifyCallback) -> None:
        self._notify = callback

    async def enqueue(
        self,
        draft: Draft,
        chat_id: int,
        mode: ReplyMode,
        preview_text: str,
        chat_title: str,
    ) -> None:
        if mode == ReplyMode.DRAFT_ONLY:
            self._repo.audit("draft_created", chat_id=chat_id, draft_id=draft.id)
            return

        item = self._repo.create_approval_item(draft.id, chat_id)
        if self._notify:
            control_msg_id = await self._notify(draft, chat_id, preview_text, chat_title)
            item.control_message_id = control_msg_id
            item.notified_at = datetime.now(timezone.utc)

    async def approve(self, draft_id: int, actor: str = "operator") -> Draft | None:
        draft = self._repo.db.get(Draft, draft_id)
        if not draft:
            return None
        draft.status = DraftStatus.APPROVED
        item = self._repo.get_approval_by_draft_id(draft_id)
        if item:
            item.resolution = ApprovalResolution.APPROVE
            item.resolved_at = datetime.now(timezone.utc)
        self._repo.audit("draft_approved", actor=actor, draft_id=draft_id)
        return draft

    async def reject(self, draft_id: int, actor: str = "operator") -> None:
        draft = self._repo.db.get(Draft, draft_id)
        if not draft:
            return
        draft.status = DraftStatus.REJECTED
        item = self._repo.get_approval_by_draft_id(draft_id)
        if item:
            item.resolution = ApprovalResolution.REJECT
            item.resolved_at = datetime.now(timezone.utc)
        self._repo.audit("draft_rejected", actor=actor, draft_id=draft_id)

    async def edit(self, draft_id: int, new_text: str, actor: str = "operator") -> Draft | None:
        draft = self._repo.db.get(Draft, draft_id)
        if not draft:
            return None
        draft.edited_text = new_text
        draft.status = DraftStatus.APPROVED
        item = self._repo.get_approval_by_draft_id(draft_id)
        if item:
            item.resolution = ApprovalResolution.EDIT
            item.resolved_at = datetime.now(timezone.utc)
        self._repo.audit("draft_edited", actor=actor, draft_id=draft_id)
        return draft


class SendGate:
    def __init__(self, repo: Repository, policy_engine: PolicyEngine):
        self._repo = repo
        self._policy = policy_engine

    def get_final_text(self, draft: Draft) -> str:
        return draft.edited_text or draft.generated_text

    def check(
        self,
        draft: Draft,
        chat_id: int,
        classification,
        mode: ReplyMode,
    ) -> SendDecision:
        policy = self._repo.get_policy_for_chat(chat_id)
        autopilot_count = self._repo.count_autopilot_sends_today(chat_id)
        return self._policy.can_send(
            policy, draft, classification, mode, chat_id, autopilot_count
        )
