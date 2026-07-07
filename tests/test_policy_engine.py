from telegram_assistant.db.models import Classification, DraftStatus, ReplyMode
from telegram_assistant.policy.engine import PolicyEngine, SendDecision
from telegram_assistant.policy.sensitive_patterns import check_sensitive


def test_sensitive_medical_keyword():
    result = check_sensitive("دکتر گفت دارو بخورم")
    assert result.is_sensitive
    assert "medical" in result.flags


def test_sensitive_otp_pattern():
    result = check_sensitive("کد تایید: 123456")
    assert result.is_sensitive


def test_unknown_contact_forces_approval(policy_engine, sample_chat):
    from telegram_assistant.policy.sensitive_patterns import SensitivityMatch

    resolution = policy_engine.resolve_mode(
        policy=None,
        is_known_contact=False,
        sensitivity=SensitivityMatch(),
        chat_default=ReplyMode.TRUSTED_AUTOPILOT,
    )
    assert resolution.mode == ReplyMode.APPROVE_BEFORE_SEND
    assert resolution.force_approval


def test_whitelist_required_for_autopilot(policy_engine, repo, sample_chat):
    from telegram_assistant.policy.sensitive_patterns import SensitivityMatch

    policy = repo.get_or_create_policy(sample_chat.id, ReplyMode.TRUSTED_AUTOPILOT)
    policy.is_whitelisted = False

    resolution = policy_engine.resolve_mode(
        policy=policy,
        is_known_contact=True,
        sensitivity=SensitivityMatch(),
        chat_default=ReplyMode.APPROVE_BEFORE_SEND,
    )
    assert resolution.mode == ReplyMode.APPROVE_BEFORE_SEND
