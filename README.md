# Socratic Tutor

A web app where a Year 8 student works through a science topic (Cells) with a Socratic AI tutor that guides with questions and never hands over the answer. Built for the Valearnis engineering take-home ([brief](docs/BRIEF.md)).

> Status: **M1 streaming spike**. A test page streams one tutor reply over SSE.

## Stack

- **Backend:** Django 5 + Django Ninja on ASGI (uvicorn), Python 3.12
- **Frontend:** React + TypeScript + Vite
- **LLM:** Anthropic Python SDK: tutor `claude-sonnet-5-5`, assessor `claude-haiku-5-5` (set by env vars)
- **DB:** SQLite locally for now; Postgres from M2

Design decisions and trade-offs: [docs/DECISIONS.md](docs/DECISIONS.md).

## Layout

```
backend/    Django project (config/) + tutor app + tests/
frontend/   Vite React TS app
data/       Topic data (year8-science-cells.json, used as given)
docs/       Brief, decisions log, AI usage log
scripts/    One-off checks (e.g. check_forced_tool_choice.py)
```

## Run locally

```bash
cp .env.example .env   # then fill in ANTHROPIC_API_KEY
```

Backend (port 8000):

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
```

```bash
cd backend && .venv/bin/uvicorn config.asgi:application --reload --port 8000
```

Frontend (port 5173, proxies `/api` to the backend):

```bash
cd frontend && npm install && npm run dev
```

To run it like production (Django serves the built React app on :8000):

```bash
cd frontend && npm run build
```

## Tests

```bash
cd backend && .venv/bin/pytest
```

## Still to write

Architecture, deployment URL, evals, demo video, and Part 2 notes. These are added in M9.
