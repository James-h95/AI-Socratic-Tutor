# AI usage log

One line per milestone: what the AI generated, what James changed or rejected.

- **Planning (2026-11-27):** Claude Code reviewed the brief, critiqued the stack/data model and proposed answers to the 5 open decisions. James changed: two Part 2 features (main + small), sticky "secure" with full history kept, server-chosen target outcome, stricter evidence check (fuzzy match, no agreement/echo), `attempt` field; asked for proof of the forced-tool-call claim before relying on it.
- **M0 scaffold (2026-11-27):** Claude Code generated the folder layout, Django project (env-driven settings, `settings_test.py`, Ninja `/api/health` + test), Vite React TS app (demo content removed, `/api` dev proxy, health-check page), `.env.example`, README stub, `docs/BRIEF.md` transcription, and `scripts/check_forced_tool_choice.py`. James: _(fill in what you changed/rejected after review)_.
- **M1 streaming spike (2026-12-01):** Claude Code wrote `llm.py`, `sse.py`, the spike endpoint and its tests (mocked LLM), the SPA route plus WhiteNoise, the Dockerfile, the frontend SSE reader and the spike page, and ran the forced-tool_choice proof. James: _(fill in after review)_.
