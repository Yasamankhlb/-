# AGENTS.md

## Cursor Cloud specific instructions

### Repository layout (important)

`main` is intentionally almost empty (placeholder `README.md`). The actual code
lives on two **independent Python products**, each on its own branch:

| Product | Branch | What it is | Runtime shape |
|---|---|---|---|
| **ParsiVision** | `cursor/persian-ocr-startup-17bf` | Persian (Farsi) OCR + structured document/invoice extraction CLI/library | Runs and exits per command; no server/ports; fully offline |
| **Telegram Personal Assistant** | `cursor/telegram-hermes-assistant-ee3b` | Secure personal Telegram assistant (Telethon + Hermes LLM + control bot) | Single long-running polling process; no inbound ports; needs live credentials for true end-to-end |

Neither product exposes an HTTP port. To work on a product, check out its branch;
the update script installs whichever product is checked out.

### Environment / setup

- System Python is `python3` (3.12) — there is **no `python` alias**; always call `python3`.
- Dependencies are installed with `pip install -e ".[dev]"` at the repo root. The
  startup update script does this automatically when a `pyproject.toml` is present
  (no-op on the empty `main`), so a fresh VM already has deps for the checked-out branch.
- pip installs into the user site (`~/.local`). Console scripts (`parsivision`,
  `telegram-assistant`, `pytest`) land in `~/.local/bin`, which is already on `PATH`
  in login shells via `~/.profile`. If a non-login shell lacks it, either prepend
  `~/.local/bin` to `PATH` or invoke via modules (e.g. `python3 -m pytest`,
  `python3 -m telegram_assistant.main`, `python3 -m parsivision.cli`).
- **Tesseract OCR** (`tesseract-ocr` + `fas`/`ara` language packs + `fonts-noto`) is a
  system dependency required by ParsiVision's baseline backend. It is baked into the VM
  image, not the update script. ParsiVision degrades gracefully / skips model-dependent
  tests when Tesseract is absent.

### Running / testing per product

Standard commands are documented in each branch's `README.md`; the non-obvious bits:

- **ParsiVision** (`cursor/persian-ocr-startup-17bf`): runs fully offline.
  - Tests: `python3 -m pytest -q`
  - End-to-end demo (gen → OCR → eval → extract): `python3 examples/run_demo.py`
  - CLI: `parsivision {gen,ocr,eval,extract,datasets} ...`
- **Telegram Personal Assistant** (`cursor/telegram-hermes-assistant-ee3b`):
  - Tests (offline, no credentials needed): `python3 -m pytest tests/ -v`
  - DB init (safe defaults, SQLite at `data/assistant.db`): `python3 scripts/init_db.py`
  - Run: `python3 -m telegram_assistant.main` — this wires up the DB, policy engine,
    services, and control bot, then **requires live credentials** (`TELEGRAM_API_ID`,
    `TELEGRAM_API_HASH`, `TELEGRAM_SESSION_STRING`, `CONTROL_BOT_TOKEN`,
    `OPERATOR_TELEGRAM_USER_ID`, plus an LLM key like `OPENROUTER_API_KEY`). Without
    them it raises a clear `ValueError` at the Telegram connect step. Copy
    `.env.example` → `.env` to configure; the unit/safety tests, DB init, and policy
    engine all run without any live services.

### Linting

Neither product defines a linter (no ruff/flake8/black/eslint config). The
`pytest` suites are the automated check. Do not assume a `lint` command exists.
