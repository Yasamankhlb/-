from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from enum import Enum
from zoneinfo import ZoneInfo

from telegram_assistant.config import is_kill_switch_active, load_policy_config
from telegram_assistant.db.models import Classification, ContactPolicy, Draft, DraftStatus, ReplyMode
from telegram_assistant.policy.rate_limiter import RateLimiter
from telegram_assistant.policy.sensitive_patterns import SensitivityMatch


class SendDecision(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    DENY_AUTOPILOT = "deny_autopilot"
    REQUIRE_APPROVAL = "require_approval"


@dataclass
class PolicyResolution:
    mode: ReplyMode
    force_approval: bool
    reasons: list[str]


class PolicyEngine:
    def __init__(self, rate_limiter: RateLimiter):
        self._policy = load_policy_config()
        self._rate_limiter = rate_limiter

    def resolve_mode(
        self,
        policy: ContactPolicy | None,
        is_known_contact: bool,
        sensitivity: SensitivityMatch,
        chat_default: ReplyMode,
    ) -> PolicyResolution:
        reasons: list[str] = []
        overrides = self._policy.get("classification_overrides", {})

        if overrides.get("force_approval_on_sensitive") and sensitivity.is_sensitive:
            reasons.append("sensitive_content")
            return PolicyResolution(
                mode=ReplyMode.APPROVE_BEFORE_SEND,
                force_approval=True,
                reasons=reasons,
            )

        if overrides.get("force_approval_on_unknown_contact") and not is_known_contact:
            reasons.append("unknown_contact")
            return PolicyResolution(
                mode=ReplyMode.APPROVE_BEFORE_SEND,
                force_approval=True,
                reasons=reasons,
            )

        if policy and policy.blocked:
            reasons.append("blocked")
            return PolicyResolution(
                mode=ReplyMode.DRAFT_ONLY,
                force_approval=True,
                reasons=reasons,
            )

        mode = policy.mode if policy else chat_default
        force = mode != ReplyMode.TRUSTED_AUTOPILOT

        if mode == ReplyMode.TRUSTED_AUTOPILOT and not (policy and policy.is_whitelisted):
            reasons.append("not_whitelisted")
            mode = ReplyMode.APPROVE_BEFORE_SEND
            force = True

        return PolicyResolution(mode=mode, force_approval=force, reasons=reasons)

    def can_send(
        self,
        policy: ContactPolicy | None,
        draft: Draft,
        classification: Classification,
        mode: ReplyMode,
        chat_id: int,
        autopilot_count_today: int,
    ) -> SendDecision:
        if is_kill_switch_active():
            return SendDecision.DENY

        if not policy:
            return SendDecision.DENY

        if policy.blocked:
            return SendDecision.DENY

        if classification == Classification.SENSITIVE:
            return SendDecision.REQUIRE_APPROVAL

        if self._rate_limiter.is_global_rate_limited():
            return SendDecision.DENY

        if self._rate_limiter.is_chat_rate_limited(chat_id):
            return SendDecision.DENY

        if mode == ReplyMode.TRUSTED_AUTOPILOT:
            if not policy.is_whitelisted:
                return SendDecision.DENY_AUTOPILOT
            if classification not in (Classification.CAN_AUTO_REPLY, Classification.ROUTINE):
                return SendDecision.DENY_AUTOPILOT
            if autopilot_count_today >= policy.max_auto_replies_per_day:
                return SendDecision.DENY_AUTOPILOT
            if self._in_quiet_hours(policy) and classification != Classification.URGENT:
                return SendDecision.DENY_AUTOPILOT
            return SendDecision.ALLOW

        if draft.status == DraftStatus.APPROVED:
            return SendDecision.ALLOW

        return SendDecision.REQUIRE_APPROVAL

    def _in_quiet_hours(self, policy: ContactPolicy) -> bool:
        start = policy.quiet_hours_start or self._policy.get("defaults", {}).get("quiet_hours_start")
        end = policy.quiet_hours_end or self._policy.get("defaults", {}).get("quiet_hours_end")
        tz_name = policy.timezone or self._policy.get("defaults", {}).get("timezone", "UTC")
        if not start or not end:
            return False

        tz = ZoneInfo(tz_name)
        now = datetime.now(tz).time()
        start_t = time.fromisoformat(start)
        end_t = time.fromisoformat(end)
        if start_t <= end_t:
            return start_t <= now <= end_t
        return now >= start_t or now <= end_t

    def apply_whitelist_from_config(self, repo) -> None:
        for entry in self._policy.get("whitelist", []):
            chat = repo.get_chat_by_telegram_id(str(entry["telegram_chat_id"]))
            if not chat:
                continue
            policy = repo.get_or_create_policy(
                chat.id, ReplyMode(entry.get("mode", "trusted_autopilot"))
            )
            policy.is_whitelisted = True
            policy.max_auto_replies_per_day = entry.get(
                "max_auto_replies_per_day",
                self._policy.get("defaults", {}).get("max_auto_replies_per_day", 5),
            )
            policy.allowed_topics = entry.get("allowed_topics", [])
            policy.quiet_hours_start = entry.get("quiet_hours_start")
            policy.quiet_hours_end = entry.get("quiet_hours_end")
            policy.escalation_keywords = entry.get("escalation_keywords", [])
