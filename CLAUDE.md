# Crypto index fund (Leon)

When Leon says **"resume"**: read `HANDOFF.md` only, then in one sentence say what you're about to do and start its "Next" section. Read spec files in `.md/` only when a step needs them.

Rules (full version in `.md/00_project_instructions.md`):
- **Pacing:** one step at a time. Stop after each step and wait for "next". Replies are at most about 250 words plus code.
- **Code:** comment every non-obvious line in plain English, and explain any error before fixing it.
- **Libraries:** pandas, numpy, requests, python-dotenv, matplotlib. Ask before adding others.
- **Python:** use `.\.venv\Scripts\python.exe`.
- **Keys:** never print, log or ask for API keys. Load them via `os.getenv` from `.env`.
- **API calls:** trading code and authenticated Coinbase calls are allowed (Leon, 2026-11-14). Live orders are sent only by Leon running the live script himself after approving the trade list; Claude never runs a command that places real orders and never schedules one. The Coinbase key is trade-only with withdrawals disabled. Before any real Blockworks call, dry-run it, show the call count, and wait for Leon's yes. One exception (Leon, 2026-11-14): `paper\monthly_run.py --real` has a standing yes, capped at 80 calls per run.
- **Spec files:** never edit them. Flag conflicts with the spec before acting.
- **Handoff:** at the end of a module, update `HANDOFF.md` instead of printing a handoff note.
