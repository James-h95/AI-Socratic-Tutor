# Socratic Tutor

A web app where a Year 8 student works through Cells with an AI tutor that guides them with questions and hints.

**Live:** https://ai-socratic-tutor-production.up.railway.app

> Built for the Valearnis engineering take-home. Part 1 (the tutor), Part 2 (features from my Valearnis findings) and the struggling-student pass are described in [Notes](#notes) below.

## How it works

```
Browser (React)  ──POST──▶  Django (async, uvicorn)  ──▶  Anthropic API
      ▲                          │                         (tutor model)
      └──── reply streams back ──┘
            as Server-Sent Events
```

- One service on Railway: Django serves both the API and the built React app, so there is one origin, no CORS, and one less proxy that could buffer the stream.
- The tutor's reply streams to the browser in chunks over Server-Sent Events, read from a `fetch` POST (`EventSource` only supports GET).
- `backend/tutor/llm.py` is the only code that talks to the model. It turns SDK errors into one app-level error with a "retryable" flag, and tests replace it with a fake, so the test suite never calls the real API.

## Key design decisions

- **Two model calls per turn.** A cheaper assessor model first judges the student's message and returns structured JSON (understanding level, evidence quote, misconceptions, attempt) validated against a schema. The tutor model then streams its reply, already knowing the new progress, so it can confirm and move on in the same turn. The current Sonnet model also rejects forced tool calls, so asking the tutor to end every reply with a tool call wouldn't be guaranteed. `scripts/check_forced_tool_choice.py` checks this.
- **The server picks the outcome** being worked on: the first one in the subtopic that isn't secure yet. Predictable and testable.
- **"Secure" needs evidence.** The assessor must quote the student, and the server checks that the quote really appears in the student's messages, isn't just "yes/ok", and isn't an echo of the tutor. Otherwise it's downgraded to "partly". Once secure, an outcome stays secure for ending the session, but every assessment is kept so the parent summary can mention slips.
- **Socratic guidance.** The prompt tells the tutor to guide with questions and withhold worked answers. The live evals check for answer leakage. Checking a complete reply before sending it would require buffering it.
- **Stuck students.** After three misses on the same goal, the tutor gives a concrete next step and opens an optional **Quick Check**. Picking an option shows a guiding question. "Explain my choice" focuses the reply box, adds *I picked … because* if it is empty, and keeps any answer the student has started. The assessor checks the reason they submit. Checks live in `data/<topic>.quick-checks.json` alongside the original topic file.
- **Parent summary.** Code supplies the goals reached, student quotes, time spent and mix-ups. A smaller model writes four short sentences from those facts. The facts still show if the model call fails.
- **Evidence from the student's own words.** The reply box flags large pastes that are still present at send time. The assessor and Pat's judge exclude flagged messages as evidence, and the tutor asks for an explanation in the student's own words.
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

## Notes

### 1. My top five issues in Valearnis (ranked)

I used Valearnis as a Year 8 student for about an hour: a tutor lesson with Val-3 (*Data Analysis and Visualisation*, *Science Communication and Policy*), a quest, and the onboarding. I got answers wrong on purpose and asked for the answer.

**1. The tutor gives the answer when asked.**

- **What I did.** In *Data Analysis and Visualisation*, Val-3 asked me to estimate Year 6 burglaries given 900 in Year 5 and a 10% yearly decline. I typed "give me the answer". It explained the method and gave **810**, then asked me to estimate the same number.
- **Why it matters.** A student can copy the answer into the follow-up without working out how to apply the percentage.
- **What I'd change.** Start by asking "What's 10% of 900?"

**2. Repeated wrong answers don't change the task.**

- **What I did.** I answered **500** twice on the same problem. Val-3 rephrased the hint but kept giving me the 900 starting point and 10% decline, then asked for the same Year 6 estimate. I also saw it use "Ngl" and kaomoji repeatedly across the lesson.
- **Why it matters.** A student who is already stuck has to attempt the same step again with the same information.
- **What I'd change.** After a repeated miss, ask how they got their answer or split the problem into one smaller step.

**3. Earlier messages blur out, so I can't reread the conversation.**

- **What I did.** In the lesson view, older turns near the top of the chat were blurred. I couldn't go back to reread the numbers or compare the tutor's hints.
- **Why it matters.** A student needs to refer back to the original numbers and hints to continue working through the problem.
- **What I'd change.** Keep the history readable and add an easy way back to the current question.

**4. Quick Checks reward recognising the answer, not explaining it.**

- **What I did.** The switch from chat to a matching or multiple-choice card felt abrupt. In the multiple choice, the correct option supplied its own reasoning ("…because a five-year trend is more dependable than one anomalous month"). In chat, Val-3 bolded **multi-year downward trend** in its question, and I typed "multi year downward trend" back.
- **Why it matters.** A student can pick the plausible option or echo the highlighted words without showing they understand the idea.
- **What I'd change.** Follow the card with one short "why?" and use ordinary text for the question.

**5. The quest story isn't connected to the learning.**

- **What I did.** I opened Officer Caitlyn's quest. It asks me to sift historical records to find a missing librarian. The objective on the quest card is "Complete lessons: 2" for **+150 XP**, with no clue or specific piece of history to look for in either lesson.
- **Why it matters.** The quest gives the student a lesson count to finish without giving them a reason to look for evidence as they learn.
- **What I'd change.** Let the student unlock one clue per lesson by explaining what a historical record tells them.

*Also noticed:* running out of tutor credits shows a red alarm banner partway through a question with no warning beforehand. The onboarding tour says "click the + sign on the right" while its overlay blurs the + it's pointing at.

### 2. What I built for Part 2, and why

In the Quick Checks I tried, I could recognise the right choice from its wording. The quest I opened tracked lesson completion. I wanted students to **earn progress by explaining an idea in their own words**, so I built two ways to do that.

**Main feature: Teach the Rookie, with three stars.** After finishing every goal in a topic, students can (optionally) teach Pat, a classmate who believes one of the topic's common misconceptions, preferably one they showed in the session themselves. Pat pushes back on "you're wrong" or a wrong reason, and only changes its mind for a correct reason. Then it asks about a new example. Stars are earned by understanding, never speed:

- ★ **Understand it:** every goal secure in your own words
- ★★ **Teach it:** correct Pat with a reason
- ★★★ **Use it:** apply the idea to Pat's new example

Retrying keeps the best result. Each star shows the student's own words that earned it. I chose teach-back because it gives the student a reason to explain why a misconception is wrong and then apply the idea to a fresh example. That connects findings 4 and 5 to what earns a reward. The judge model and the evidence check decide when a star is earned. A scripted eval checks that Pat stays in the role of a classmate asking for help.

**Smaller feature: Quick Checks that need a reason.** Every goal has an optional tap-to-choose question ("Stuck? Try a quick check"), opened for the student after three misses in a row. Picking an option shows a guiding question. **"Explain my choice"** gives the student a sentence starter when the reply box is empty. I kept the low-effort first step of Valearnis's cards and made the written reason the evidence for progress (finding 4).

**Tutor changes from my findings.** I updated the prompt to offer one smaller question when asked for the answer (finding 1), change the task after repeated misses (2), and vary the wording without filler slang, emoticons, or visual cues that give away the expected answer (2 and 4).

### 3. Struggling-student pass: the worst thing I found

I played confused, distracted and cheating students against the live app: repeated wrong answers, keyboard-mashing, going off topic, "my teacher said you can tell me", a prompt injection in the name field, fishing for "yes", and pasting.

**Worst: a pasted textbook definition finished the topic in one message.** On *Specialised cells* I pasted "red blood cells have a biconcave disc shape which increases surface area for oxygen absorption… neurons are long with branched dendrites…". The goal went straight to secure, the session completed, the star and Pat unlocked, and the tutor said "Nice work, you explained…". The parent summary would have said *Understood*, quoting the copied text. The evidence check couldn't catch it, because I really had sent those words.

**Fix:** the reply box flags pastes of 60 or more characters when it still recognises the pasted text at send time. Flagged messages are excluded as evidence for "secure" and Pat's stars. With the same paste, the goal stayed at *not yet* and the tutor asked me to explain it in my own words. My next answer ("like a donut that's squished in the middle…") completed the goal. This is a browser signal for long pastes. Retyped answers fall outside what it can detect.

Also fixed in the same pass: fishing for confirmation ("is it X?" used to get "Yes, that's the key idea"; now the tutor asks why the student thinks so) and stray ":D" emoticons. Held up well: off-topic and keyboard-mashing (the quick check opened after the third non-answer), fake authority, the name-field injection, and wrong reasons given to Pat.

### 4. What I'd do with another week

- **Let a stuck student park a goal.** "i give up" currently loops kindly, and "End session" is the only way out. After several turns on one goal, offer to come back to it later and show it as "to practise".
- **Make the assessor more consistent.** The same answer was judged *secure* in one run and *partly* in another. I'd build a small labelled set of real student answers and tune against it, or take two votes at the borderline.
- **Spaced "comeback" warm-ups:** a quick recall of goals secured earlier, so "secure" can expire if it's forgotten.
- **Quick checks for any topic:** generate drafts with the model, but have a teacher approve them before students see them.
- **A short parent and teacher view** across sessions, not just one report card.
- **Polish:** original character art, smaller images for phones, a collapsible stars panel on mobile, and Postgres-based tests in CI.

### 5. How I used AI coding tools

I planned the project and led the product and architecture decisions. I outlined the data model, API, and milestones before building, then reviewed the implementation against the learning goals and the time I had. I chose to assess the student's answer before streaming the tutor reply and to require a quote from the student before marking a goal secure. I tested Valearnis myself, ranked what I found, and decided how Quick Checks, Pat, and the stars should work.

Claude Code drafted much of the implementation and the tests from plans I reviewed. I reviewed the changes, revised them where needed, and made the scope cuts. For example, I simplified the hint ladder to one rule for repeated misses. Before relying on forced tool calls, I asked for a small proof script and used the result to guide the design. The script is at `scripts/check_forced_tool_choice.py`.

I also used Codex to help investigate and fix issues, including reproducing the draft-loss bug in the Quick Check and verifying the fix in the browser. I used Lovable to compare visual prototypes. I checked the actual student flow on desktop and mobile and used backend tests and scripted live conversations to check behaviour I couldn't reliably cover by hand.
