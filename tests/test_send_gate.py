from unittest.mock import patch

from telegram_assistant.db.models import Classification, DraftStatus, ReplyMode
from telegram_assistant.policy.engine import SendDecision


def test_send_denied_without_policy(send_gate_factory, repo, sample_chat):
    repo.db.query(type(sample_chat)).delete()
    send_gate, draft, chat_id = send_gate_factory()
    decision = send_gate.check(
        draft, chat_id, Classification.ROUTINE, ReplyMode.APPROVE_BEFORE_SEND
    )
    assert decision in (SendDecision.DENY, SendDecision.REQUIRE_APPROVAL)


def test_send_requires_approval_for_sensitive(send_gate_factory):
    send_gate, draft, chat_id = send_gate_factory()
    decision = send_gate.check(
        draft, chat_id, Classification.SENSITIVE, ReplyMode.APPROVE_BEFORE_SEND
    )
    assert decision == SendDecision.REQUIRE_APPROVAL


@patch("telegram_assistant.policy.engine.is_kill_switch_active", return_value=True)
def test_kill_switch_blocks_send(mock_kill, send_gate_factory):
    send_gate, draft, chat_id = send_gate_factory()
    draft.status = DraftStatus.APPROVED
    decision = send_gate.check(
        draft, chat_id, Classification.ROUTINE, ReplyMode.APPROVE_BEFORE_SEND
    )
    assert decision == SendDecision.DENY


def test_approved_draft_can_send(send_gate_factory):
    send_gate, draft, chat_id = send_gate_factory()
    draft.status = DraftStatus.APPROVED
    decision = send_gate.check(
        draft, chat_id, Classification.ROUTINE, ReplyMode.APPROVE_BEFORE_SEND
    )
    assert decision == SendDecision.ALLOW
