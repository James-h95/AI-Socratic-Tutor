# CLAUDE.md — Socratic Tutor (Valearnis take-home)

## What this project is

A web app where a Year 8 student works through one science topic (Cells) with a Socratic AI tutor: the tutor guides with questions and never hands over the answer. Built as a take-home for Valearnis (AI + EdTech startup). Due 3 Dec 2026. Full brief: `docs/BRIEF.md`.

I (James) must be able to explain and defend every part of this codebase in a follow-up call. Your job is to help me build it, not to build it for me.

## Working rules (follow these every session)

1. Plan before code. For any non-trivial change, propose a plan and wait for my approval.
2. Small milestones. One milestone at a time (see below). Each ends in something runnable and tested.
3. Explain your reasoning. When you make a design choice, say why and what the alternative was.
4. Log decisions. Append significant decisions + trade-offs to `docs/DECISIONS.md` (date, decision, why, alternatives).
5. Log AI usage. Append a one-line note to `docs/AI_USAGE.md` for each milestone: what you generated, what I changed or rejected.
6. No secrets in code. All keys via environment variables; keep `.env.example` up to date.
7. Don't modify `data/year8-science-cells.json`. It must be used as given.
8. Prefer boring, readable code over clever code. No unnecessary dependencies.

## Requirements (Part 1 — summarised from the brief)

1. Student picks a subtopic and starts a session; tutor opens with a question, not an explanation.
2. Tutor replies stream into the UI as generated.
3. Tutor never gives the answer, even when asked outright ("just tell me"). Age-appropriate for 13–14.
4. Every tutor turn also returns structured data (JSON schema or tool call): the outcome being worked on + understanding level (`not_yet` | `partly` | `secure`). Persist it.
5. Progress panel shows each outcome's status, updating live during the session.
6. Session ends when every outcome in the subtopic is secure, or the student stops → show a parent summary readable in ~30 seconds.
7. Sessions persist: refresh or return tomorrow and continue. No real auth (name or anonymous ID).
8. Handle real failures: model error/timeout mid-reply, rate limits, empty or very long messages.

Stack constraints: React + TypeScript frontend; Python backend (Django preferred); any DB; any current LLM via official SDK; deployed to a public URL; backend tests.

Optional (nice to have): handling a student who is stuck / wrong 3 times in a row; keeping long sessions within context.

Part 2 (later): a feature of my choosing based on findings from using Valearnis; then a "struggling student" pass.

## Topic data

`data/year8-science-cells.json` — 1 topic, 3 subtopics, 5 outcomes (LO1–LO5), plus a `misconceptions` list per subtopic.

- Load it through one small module (`topics.py` or similar). Nothing else hard-codes "Cells".
- Code should work with any topic file of the same shape.
- Use `misconceptions` in the tutor prompt (probe for them) and in assessment (flag when shown).

## Stack (proposed — confirm in plan mode)

- Backend: Django 5 + Django Ninja (Pydantic schemas), served via ASGI (uvicorn). Postgres.
- LLM: Anthropic Python SDK (`AsyncAnthropic`). Model names in env vars: `TUTOR_MODEL` (e.g. a Sonnet model) and `ASSESSOR_MODEL` (e.g. a Haiku model). Switching models = config change only.
- Frontend: React + TypeScript + Vite.
- Streaming: Server-Sent Events over a `fetch` POST (not `EventSource`, which is GET-only). Event types: `token`, `assessment`, `done`, `error`.
- Deploy (to decide): backend on Render/Railway/Fly; frontend on Vercel/Netlify; managed Postgres. Watch for proxy buffering on SSE (`Cache-Control: no-cache`, `X-Accel-Buffering: no`).

## Draft data model (James's design — critique, don't silently change)

- `Student`: id, display_name, created_at
- `Session`: id, student, subtopic_id, status (`active` | `completed` | `stopped`), parent_summary, created_at, updated_at
- `Message`: id, session, role (`tutor` | `student`), content, status (`complete` | `partial` | `failed`), created_at
- `OutcomeAssessment`: id, session, message (tutor turn), outcome_id, level (`not_yet` | `partly` | `secure`), evidence (quote of student's words), created_at. Current status of an outcome = latest assessment.

## Draft API

- `GET /api/topic` → subtopics + outcomes from the JSON
- `POST /api/students` → create/find student by name or anon id
- `GET /api/students/{id}/sessions` → list sessions (for resuming)
- `POST /api/sessions` → create session; tutor's opening question
- `GET /api/sessions/{id}` → messages + current outcome statuses
- `POST /api/sessions/{id}/messages` → SSE stream of the tutor reply, then assessment
- `POST /api/sessions/{id}/end` → stop session + generate parent summary

## Open design decisions (discuss with me before choosing)

Decided 2026-11-27: see `docs/DECISIONS.md` (D1–D10). That file wins where it differs from the drafts above.

1. Structured output: tutor emits a tool call at end of its reply vs separate assessor call after the reply.
2. Context management for long sessions (last N turns + running summary + outcome statuses?).
3. Where "never give the answer" is enforced: prompt only, or prompt + a check before/after sending.
4. "Secure" must require evidence — how strict, and how shown in the UI.
5. Partial-stream failure UX: save partial reply, show retry; idempotency of retries.

## Milestones

- M0 Repo scaffold: `backend/`, `frontend/`, `data/`, `docs/`, `.env.example`, README stub.
- M1 Streaming spike, deployed: Django async view streams one Claude reply to a React page. (Go/no-go check for Django streaming on the chosen host.)
- M2 Models + migrations + topic loader + create session with tutor opening question.
- M3 Chat turn end-to-end: streamed reply + structured assessment persisted + live progress panel.
- M4 End conditions + parent summary.
- M5 Resume: student identity in the browser, session list, reload mid-session.
- M6 Failure handling (req 8): timeouts, mid-stream errors, rate limits/backoff, input validation, per-session rate limit.
- M7 Backend tests with a mocked LLM + `evals/` script running scripted adversarial students against the real model (answer leakage, tone, "just tell me", prompt injection, wrong ×3, off-topic, long paste).
- M8 Part 2 features: one main + one small feature (chosen from my Valearnis findings; see D10).
- M9 Struggling-student pass fixes, README (architecture, decisions, how to run/test, demo video), notes.

## Design

Visual style inspired by Valearnis's look: a dark navy theme. **Never use Valearnis logos, mascot or illustrations.** Restyling is visual only and must not change data fetching, streaming, state or API logic.

### Tokens (single source of truth: CSS variables; no hard-coded colours in components)

```css
--bg: #18306C;
--panel: #182448;
--surface: #243C9C;
--primary: #243D9D;
--primary-2: #1E49B0;
--chip-gradient: linear-gradient(90deg, #4A90E2, #6172E8, #A78BFA);
--accent: #F0A848;
--text: #E8F4FD;
```

- Fonts (Google Fonts): **Open Sans** for body, **Plus Jakarta Sans** for headings.
- Radius: 12–16px for cards and buttons; pills fully rounded. Buttons are bold (700).

### Style direction

- Dark navy app theme. Friendly and playful but clean, aimed at 13–14 year olds.
- Rounded, soft cards; generous spacing; large readable text.
- Use gold (`--accent`) sparingly: for highlights and the moment an outcome becomes "secure" (small celebration animation; respect `prefers-reduced-motion`).

### Layout patterns

- **Subtopic picker:** the tutor's opening message shows the subtopics as clickable gradient chips inside the chat bubble.
- **Session screen:** progress panel as a left sidebar (outcomes, status, evidence on hover); chat on the right.
- **Section headings:** thin coloured accent bar on the left.
- **Parent summary:** a separate, light, report-card style view.
- **"Tutor got interrupted — Retry":** styled clearly but calmly (not alarm-red).

### Constraints

- Tailwind theme config or CSS variables; never hard-coded colours.
- Text meets WCAG AA contrast on dark backgrounds (4.5:1 for normal text, 3:1 for large/bold ≥ 18.66px).
- Works on mobile and iPad: the sidebar collapses on small screens.

### Measured contrast (2026-12-01)

- `--text` passes everywhere: 11.2 on `--bg`, 13.6 on `--panel`, 8.5 on `--surface`, 8.4 on `--primary`, 7.1 on `--primary-2`.
- `--accent` as text: 6.2 on `--bg`, 7.5 on `--panel`, 4.7 on `--surface` (all pass). `--panel` text on an `--accent` fill: 7.5.
- **Light text on `--chip-gradient` fails** (2.4–3.7). Chips need dark text, darker stops, or a gradient border around a `--surface` fill. Decided in `docs/DECISIONS.md`.

## Commands

(Fill in as the project is set up: run backend, run frontend, run tests, run evals, deploy.)

- Backend setup: `cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt` (runtime-only deps are in `requirements.txt`)
- Run backend: `cd backend && .venv/bin/uvicorn config.asgi:application --reload --port 8000` (needs `.env` with `DJANGO_DEBUG=true` or a `DJANGO_SECRET_KEY`)
- Run frontend: `cd frontend && npm run dev` (proxies `/api` → `localhost:8000`)
- Backend tests: `cd backend && .venv/bin/pytest` (uses `config.settings_test`; no `.env` needed)
- Frontend build / lint: `cd frontend && npm run build` / `npm run lint`
- Production-like local run: `cd frontend && npm run build`, then run the backend; open http://localhost:8000
- Deploy: Railway builds the root `Dockerfile` on push to `main` (env vars set in the Railway dashboard)
- Forced tool_choice check (D1): `backend/.venv/bin/python scripts/check_forced_tool_choice.py`
