# Telegram Personal Assistant

Secure personal Telegram assistant powered by [Hermes Agent](https://github.com/NousResearch/hermes-agent) for AI reasoning, Telethon for personal-account message access, and a control bot for approvals and alerts.

## Architecture

- **Telethon (MTProto)**: reads personal messages, channels, and bots; sends replies only after policy checks
- **Hermes `AIAgent`**: classifies messages, drafts Persian replies, generates daily digests
- **Control bot**: approval queue, alerts, kill switch, digest delivery
- **SQLite**: chats, messages, drafts, policies, audit logs

## Prerequisites

1. Python 3.11+
2. Telegram API credentials from [my.telegram.org](https://my.telegram.org/apps)
3. Control bot token from [@BotFather](https://t.me/BotFather)
4. Your Telegram user ID (message [@userinfobot](https://t.me/userinfobot))
5. LLM API key (e.g. `OPENROUTER_API_KEY` for Hermes)

## Setup

```bash
cp .env.example .env
# Edit .env with your credentials

pip install -e ".[dev]"
# or: uv sync

python scripts/init_db.py
python scripts/login_telegram.py   # one-time; copies TELEGRAM_SESSION_STRING to .env
```

Configure whitelisted contacts in `policy_config.yaml` under `whitelist`.

## Run

```bash
python -m telegram_assistant.main
```

## Control bot commands

| Command | Description |
|---------|-------------|
| `/status` | Service and kill-switch status |
| `/pending` | List drafts awaiting approval |
| `/kill` | Activate kill switch (blocks all sends) |
| `/resume` | Deactivate kill switch |

Approval cards include inline **Approve**, **Reject**, and **Edit** buttons. To edit, tap Edit and reply to the card with your revised text.

## Reply modes

| Mode | Behavior |
|------|----------|
| `draft_only` | Generate draft only; no notification |
| `approve_before_send` | Default for personal chats; requires operator approval |
| `trusted_autopilot` | Auto-send for whitelisted contacts on routine messages only |

Sensitive content (medical, legal, financial, conflict, credentials, etc.) always requires approval.

## Daily digest

Configured via `DIGEST_CRON` and `DIGEST_TIMEZONE` in `.env` (default: 08:00 Asia/Tehran). Summaries are in Persian and delivered via the control bot.

## Security

- Never auto-replies to unknown contacts
- Kill switch via env, file (`data/kill.switch`), or `/kill`
- Rate limits in `policy_config.yaml` and `.env`
- Audit trail in `audit_logs` table
- Style memory stores hashed, redacted excerpts only

## Tests

```bash
pytest tests/ -v
```

## Project layout

```
src/telegram_assistant/   # Main package
policy_config.yaml        # Safety policies and whitelists
style_profile.md          # Persian tone guide
schema.sql                # Database schema reference
scripts/                  # init_db, login_telegram
tests/                    # Safety rule tests
```

## Optional: Hermes gateway

For bot-only interaction (not personal inbox), you can also run Hermes gateway separately:

```bash
hermes gateway setup
hermes gateway start
```

This project uses Telethon for personal-account access, which the Hermes bot gateway cannot provide.
