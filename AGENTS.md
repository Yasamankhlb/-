# AGENTS.md

## Cursor Cloud specific instructions

### Product

**Instagram DM Auto-Reply** — FastAPI webhook that receives Meta Instagram Messaging
events and replies with a fixed Persian text (`AUTO_REPLY_TEXT`).

### Run

```bash
cp .env.example .env   # fill PAGE_ACCESS_TOKEN + VERIFY_TOKEN
pip install -e ".[dev]"
python3 -m instagram_auto_reply.main   # http://0.0.0.0:8000
python3 -m pytest -q
```

Requires a **public HTTPS** URL for Meta webhooks (e.g. `ngrok http 8000`). Callback path: `/webhook`.

### Gotchas

- Use `python3` (no `python` alias).
- Instagram account must be **Professional** (Business/Creator) linked to a Facebook Page.
- App Secret / Page token must live only in `.env` (gitignored) — never commit them.
- Without `PAGE_ACCESS_TOKEN`, webhook verify/receive works but send fails (logged).
- Echo events (`is_echo`) are skipped to avoid reply loops.
- Live end-to-end needs Meta dashboard webhook subscription to `messages` + a tester IG account DMing the business account.
- No linter configured; pytest is the check.
