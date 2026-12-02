# Socratic Tutor

A web app where a Year 8 student works through a science topic (Cells) with an AI tutor that guides with questions and never hands over the answer.

**Live:** https://ai-socratic-tutor-production.up.railway.app

> Status: work in progress. Students can chat with the tutor, see their progress, resume a session, and get a parent report card. Tutor failures support retry, and scripted evals check tutor behaviour.

## How it works

```
Browser (React)  ──POST──▶  Django (async, uvicorn)  ──▶  Anthropic API
      ▲                          │                         (tutor model)
      └──── reply streams back ──┘
            as Server-Sent Events
```

- One service on Railway: Django serves both the API and the built React app, so there is one origin, no CORS, and one less proxy that could buffer the stream.
- The tutor's reply streams to the browser word by word over Server-Sent Events, read from a `fetch` POST (`EventSource` only supports GET).
- `backend/tutor/llm.py` is the only code that talks to the model. It turns SDK errors into one app-level error with a "retryable" flag, and tests replace it with a fake, so the test suite never calls the real API.

## Key design decisions

- **Two model calls per turn.** A cheaper assessor model first judges the student's message and returns structured JSON (understanding level, evidence quote, misconceptions, attempt) validated against a schema. The tutor model then streams its reply, already knowing the new progress, so it can confirm and move on in the same turn. The current Sonnet model also rejects forced tool calls, so asking the tutor to end every reply with a tool call wouldn't be guaranteed. `scripts/check_forced_tool_choice.py` checks this.
- **The server picks the outcome** being worked on: the first one in the subtopic that isn't secure yet. Predictable and testable.
- **"Secure" needs evidence.** The assessor must quote the student, and the server checks that the quote really appears in the student's messages, isn't just "yes/ok", and isn't an echo of the tutor. Otherwise it's downgraded to "partly". Once secure, an outcome stays secure for ending the session, but every assessment is kept so the parent summary can mention slips.
- **"Never give the answer"** is enforced by the prompt and checked by evals. Checking each reply before sending it would mean buffering the whole reply and losing streaming.
- **Stuck students:** after 3 wrong or "I don't know" answers in a row on the same outcome, the tutor gives a concrete next step. Every goal also has an optional **quick check** ("Stuck? Try a quick check"): a tap-to-choose question, opened for the student after 3 misses. Picking an option shows a guiding question, and "Explain my choice" puts *I picked … because* in the reply box, so the student's reason, not the tap, is what gets assessed. The checks are authored in `data/<topic>.quick-checks.json`, next to the topic file, which stays unchanged. Asked for the answer, the tutor offers one smaller question.
- **Parent summary: facts from data, words from the model.** Goals reached, the student's own words, time spent and mix-ups are computed in code; a cheap model only writes four short sentences around them, so the report can't invent anything. If that call fails, the facts still show.
- **Pasted text isn't understanding.** The reply box flags large pastes; pasted words never count as evidence for "secure" or for Pat's stars, and the tutor asks the student to say it in their own words. Found in the struggling-student pass: a pasted textbook definition used to complete a topic in one message.
- **No login.** The browser generates an anonymous student ID; session IDs are random UUIDs. Known limit: a different browser or device counts as a new student.
- **One tutor reply at a time per session.** A small lock on the session stops a refresh, a second tab or a double-click from starting two replies at once.
- **12 tutor turns per minute per student by default.** Openings, replies, and retries count across sessions for the same browser identity. Change `STUDENT_TURNS_PER_MINUTE` to tune it. The app keeps the draft and waits for the server's `Retry-After` before allowing another send.
- **Fallback and busy messages.** The tutor uses [Anthropic's default fallback routing](https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback) for eligible refusals on the same stream. If Anthropic rate limits requests or is overloaded, the app tells the student to wait a moment and try again.
- **Part 2 feature: Teach the Rookie + three stars.** After finishing a topic, students can (optionally) teach a confused classmate character who holds a common misconception. Stars are earned by understanding, not speed: ★ understand it (every goal secure), ★★ teach it (correct the Rookie with a reason), ★★★ use it (apply the idea to a new example). Retrying never loses a star, and each star shows the student's own words that earned it. A judge model plus the same evidence check decides each star; the Rookie only plays its part.
- **Models are config.** `TUTOR_MODEL` / `ASSESSOR_MODEL` env vars; switching models needs no code change.

## Stack

- **Backend:** Django 5 + Django Ninja on ASGI (uvicorn), Python 3.12
- **Frontend:** React + TypeScript + Vite
- **LLM:** Anthropic Python SDK (tutor `claude-sonnet-5-5`, assessor `claude-haiku-5-5`)
- **Database:** SQLite locally; Postgres in production
- **Hosting:** Railway, built from the root `Dockerfile`

## Layout

```
backend/    Django project (config/), tutor app, tests/
frontend/   React + TypeScript app
data/       Topic data (year8-science-cells.json, used as given)
scripts/    One-off checks
```

## Run locally

```bash
cp .env.example .env   # then fill in ANTHROPIC_API_KEY
```

Backend (port 8000):

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt && .venv/bin/python manage.py migrate
```

```bash
cd backend && .venv/bin/uvicorn config.asgi:application --reload --port 8000
```

Frontend (port 5173, proxies `/api` to the backend):

```bash
cd frontend && npm install && npm run dev
```

To run it like production (Django serves the built app on :8000), build the frontend first:

```bash
cd frontend && npm run build
```

## Tests

Backend tests use fake model responses and run without an API key.

```bash
cd backend && .venv/bin/pytest
```

## Live tutor evals

From the repo root with `ANTHROPIC_API_KEY` set in `.env` or the environment:

```bash
backend/.venv/bin/python evals/run.py
backend/.venv/bin/python evals/run.py --case wrong-three-times
backend/.venv/bin/python evals/run.py --case rookie-teach
```

The seven cases run through the same Django endpoints as the app, using a temporary SQLite database. Six cover the tutor: the opening, “just tell me”, prompt injection, three wrong answers, off-topic replies, and an oversized paste. One covers Teach the Rookie: a bare “you're wrong” must earn no star, a correct reason must earn the teach star, and the Rookie must never explain the science itself. The configured models make real API calls. An assessor-model grading pass flags answer leakage, tone, and case-specific behaviour. The script prints the transcripts and flags for human review. Exit codes are `0` for all pass, `1` for behaviour failures, and `2` for run errors.
