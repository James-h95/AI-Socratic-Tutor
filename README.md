# Socratic Tutor

A web app where a Year 8 student works through Cells with an AI tutor that guides them with questions and hints.

**Live:** https://ai-socratic-tutor-production.up.railway.app

*Quickest way to try Teach the Rookie:* pick **Specialised cells** (one goal). Pat unlocks once the lesson is finished.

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

## Key design points

- **Two model calls per turn.** A cheaper assessor model first judges the student's message and returns structured JSON (understanding level, evidence quote, misconceptions, attempt) validated against a schema. The tutor model then streams its reply, already knowing the new progress, so that it can confirm and move on in the same turn. The current Sonnet model also rejects forced tool calls, so asking the tutor to end every reply with a tool call wouldn't be guaranteed. `scripts/check_forced_tool_choice.py` checks this.
- **"Secure" needs evidence.** The assessor must quote the student, and the server checks that the quote really appears in the student's messages, isn't just "yes/ok", and isn't an echo of the tutor. Otherwise it's downgraded to "partly". Once secure (goal reached), an outcome stays secure for ending the session, but every assessment is kept so the parent summary can mention slips.
- **Socratic guidance.** The prompt tells the tutor to guide with questions and withhold worked answers. The live evals check for answer leakage. Checking a complete reply before sending it would require buffering it.
- **Stuck students.** After three misses on the same goal, the tutor gives a concrete next step instead of repeating its question.
- **In-chat activities.** Each goal starts with a question in chat. After the student's first assessed reply on that goal, they can open an optional activity, such as comparing a yeast cell with a piece of onion. The tutor suggests it once if the student shows the related misconception, misses twice in a row, or asks to see something. The student can keep typing or open the activity, tap a choice, and explain their reasoning in the same reply box. A tap alone never counts as progress. Activities live in `data/<topic>.chat-activities.json` alongside the original topic file. For a goal without one, a tap-to-choose **Quick Check** (`data/<topic>.quick-checks.json`) opens after three misses instead.
- **Parent summary.** Code supplies the goals reached, student quotes, time spent and mix-ups. A smaller model writes four short sentences from those facts. The facts still show if the model call fails.
- **Evidence from the student's own words.** The reply box flags large pastes that are still present at send time. The assessor and Pat's judge exclude flagged messages as evidence, and the tutor asks for an explanation in the student's own words.
- **No login.** The browser generates an anonymous student ID; session IDs are random UUIDs. Known limit: a different browser or device counts as a new student.
- **One tutor reply at a time per session.** A small lock on the session stops a refresh, a second tab or a double-click from starting two replies at once.
- **12 tutor turns per minute per student by default.** Openings, replies, and retries count across sessions for the same browser identity. Change `STUDENT_TURNS_PER_MINUTE` to tune it. The app keeps the draft and waits for the server's `Retry-After` before allowing another send.
- **Fallback and busy messages.** The tutor uses [Anthropic's default fallback routing](https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback) for eligible refusals on the same stream. If Anthropic rate limits requests or is overloaded, the app tells the student to wait a moment and try again.
- **Part 2 feature: Teach the Rookie + three stars.** After finishing a topic, students can (optionally) teach a confused classmate character who holds a common misconception. Stars are earned by understanding, not speed: ★ understand it (every goal secure), ★★ teach it (correct the Rookie with a reason), ★★★ use it (fix Pat's mix-up in an on-screen activity, then explain why; a correct tap alone earns nothing). Retrying never loses a star, and each star shows the student's own words that earned it. A judge model plus the same evidence check decides each star; the Rookie only plays its part.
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

## NOTES

### 1. My top five issues in Valearnis (ranked)

I used Valearnis as a Year 8 student for about an hour and did the following: a tutor lesson with Val-3 (*Data Analysis and Visualisation*, *Science Communication and Policy*), a quest, and the onboarding.

**1. The tutor gives the answer when asked.**

- **What I did.** In *Data Analysis and Visualisation*, Val-3 asked me to estimate Year 6 burglaries given 900 in Year 5 and a 10% yearly decline. I typed "give me the answer". It explained the method and gave **810**, then asked me to estimate the same number.
- **Why it matters.** A student can copy the answer into the follow-up without working out how to apply the percentage.
- **What I'd change.** Start by asking "What's 10% of 900?"

**2. Repeated wrong answers don't change the task.**

- **What I did.** I answered **500** twice on the same problem. Val-3 rephrased the hint but kept giving me the 900 starting point and 10% decline, then asked for the same Year 6 estimate. I also saw it use "Ngl" and kaomoji repeatedly across the lesson.
- **Why it matters.** A student who is already stuck has to attempt the same step again with the same information.
- **What I'd change.** After a repeated miss, ask how they got their answer or split the problem into one smaller step.

**3. Earlier messages blur out, so I can't reread the conversation (visual).**

- **What I did.** In the lesson view, older turns near the top of the chat were blurred. I couldn't go back to reread the numbers or compare the tutor's hints.
- **Why it matters.** A student needs to refer back to the original numbers and hints to continue working through the problem.
- **What I'd change.** Keep the history readable and add an easy way back to the current question.

**4. Quick Checks reward recognising the answer, not explaining it.**

- **What I did.** The sudden switch from chat to a matching or multiple-choice card felt abrupt in my opinion. In the multiple choice, the correct option supplied its own reasoning ("…because a five-year trend is more dependable than one anomalous month"). In chat, Val-3 bolded **multi-year downward trend** in its question, and I typed "multi year downward trend" back.
- **Why it matters.** A student can pick the plausible option or echo the highlighted words without showing they understand the idea.
- **What I'd change.** Follow the card with one short "why?" and use ordinary text for the question.

**5. The quest story isn't connected to the learning (lack of immersion).**

- **What I did.** I opened Officer Caitlyn's quest. It asks me to sift historical records to find a missing librarian. The objective on the quest card is "Complete lessons: 2" for **+150 XP**, with no clue or specific piece of history to look for in either lesson.
- **Why it matters.** The quest gives the student a lesson count to finish without giving them a reason to look for evidence as they learn, which disconnects from the provided storyline and breaks immersion.
- **What I'd change.** Let the student unlock one clue per lesson by explaining what a historical record tells them.

### 2. What I built for Part 2, and why

In the Quick Checks I tried, I could recognise the right choice from its wording. The quest I opened tracked lesson completion. I wanted students to **earn progress by explaining an idea in their own words**, so I built two ways to do that.

**Main feature: Teach the Rookie, with three stars.** After finishing every goal in a topic, students can (optionally) teach Pat, a classmate who believes one of the topic's common misconceptions, preferably one they showed in the session themselves. Pat pushes back on "you're wrong" or a wrong reason, and only changes its mind for a correct reason. Then Pat tries the idea on something new and gets it mixed up on screen: sorting yeast and an onion plant, labelling an onion cell, or matching cells to their jobs. The student fixes it by tapping, then explains why. A correct tap alone earns no star. Stars are earned by understanding, never speed:

- ★ **Understand it:** every goal secure in your own words
- ★★ **Teach it:** correct Pat with a reason
- ★★★ **Use it:** fix Pat's new mix-up on screen and explain why

Retrying keeps the best result. Each star shows the student's own words that earned it. I chose teach-back because it gives the student a reason to explain why a misconception is wrong and then apply the idea to a fresh example. That connects findings 4 and 5 to what earns a reward. The judge model and the evidence check decide when a star is earned. A scripted eval checks that Pat stays in the role of a classmate asking for help.

**Second feature: activities woven into the conversation.** In Valearnis, the switch from chat to a matching or multiple-choice card felt abrupt, and the card's wording gave the answer away (finding 4). In my app, each goal has one short activity inside the chat: look at an onion slice, decide whether yeast or a piece of onion is a whole living thing, pick which part of a struggling cell to check first, predict which cell can use light, or choose a nerve cell shape for a long signal. The tutor invites the student when it fits what they just said, for example after "only animals have cells", and the student can open it, ignore it or keep typing. Their tap goes with their written explanation, so the next question responds to their choice. A wrong choice gets a question that sends them back to the picture rather than a correction. Only the written reason counts as evidence.

**Tutor prompt changes from my findings.** I updated the prompt to offer one smaller question when asked for the answer (finding 1), change the task after repeated misses (2), and vary the wording without filler slang, emoticons, or visual cues that give away the expected answer (2 and 4).

### 3. Struggling-student pass

**Worst: a pasted textbook definition finished the topic in one message.** On *Specialised cells* I pasted "red blood cells have a biconcave disc shape which increases surface area for oxygen absorption… neurons are long with branched dendrites…". The goal went straight to secure, the session completed, the star and Pat unlocked, and the tutor said "Nice work, you explained…". The parent summary would have said *Understood*, quoting the copied text. The evidence check couldn't catch it, because I really had sent those words.

**Fix:** the reply box flags pastes of 60 or more characters when it still recognises the pasted text at send time. Flagged messages are excluded as evidence for "secure" and Pat's stars. With the same paste, the goal stayed at *not yet* and the tutor asked me to explain it in my own words. My next answer ("like a donut that's squished in the middle…") completed the goal. This is a browser signal for long pastes. Retyped answers fall outside what it can detect.

Also fixed: fishing for confirmation. "Is it X?" used to get "Yes, that's the key idea"; now the tutor asks why the student thinks so. Held up well: off-topic replies and keyboard-mashing (the quick check opened after the third non-answer), fake authority, a prompt injection in the name field, and wrong reasons given to Pat.

### 4. What I'd do with another week

I'd spend the week improving what happens between turns, especially when a student gets stuck or moves from the tutor to Pat.

- **Make the tutor build on the student's last answer.** If a student says the cell wall gives the cell its shape, pick up that idea and ask about what the membrane does. If they keep getting stuck, offer a different example or let them mark the goal **To practise** and come back to it. In my test, "I give up" led to another question when I wanted a way to pause that goal.
- **Let the activities go further.** Each goal has one hand-written activity, and the student taps a single choice. I'd let students mark more than one thing and have Pat react to exactly what they changed, for example "You moved the wall label to the outside. Why there?"
- **Automate activity drafting and selection.** I currently write the tutor and Rookie activities by hand. I'd have a model draft activities from the curriculum and its common misconceptions, using a few reusable formats such as comparing two samples, making a prediction, or fixing a diagram. Each draft would include a learning goal, the reason the activity fits, and what a good explanation should cover. I'd review the science and examples before adding them to the app. During a lesson, the tutor could pick a reviewed activity that fits the student's latest answer or keep talking if none fits. Pat could draw from the same library for a fresh application of the idea the student just taught, including a different example on a retry.
- **Replay the conversations and check both the flow and the judgement.** I saw the same answer marked *secure* once and *partly* another time. I'd label a small set of answers from my test transcripts, including partial explanations and plausible guesses, and replay them across multiple runs. I'd check whether the assessor agrees on the evidence and whether the tutor or Pat gives a next step the student can act on.
- **Spaced reviews instead of permanent "secure".** Like WaniKani's tiers or Anki's intervals: each secure goal comes back as a short "explain it again" card after 1 day, 3 days, 1 week and so on. A good own-words answer moves it up a tier (up to *Burned*); a miss drops it back. Review cards ask for explanations, not one-word recall, so they don't reward recognising the answer (finding 4).

### 5. How I used AI coding tools

I planned the project and led the product and architecture decisions. I outlined the data model, API, and milestones before building, then reviewed the implementation against the learning goals and the time I had. I chose to assess the student's answer before streaming the tutor reply and to require a quote from the student before marking a goal secure. I tested Valearnis myself, ranked what I found, and decided how the in-chat activities, Pat, and the stars should work.

Claude Code drafted much of the implementation and the tests from plans I reviewed. I reviewed the changes, revised them where needed, and made the scope cuts. For example, I simplified the hint ladder to one rule for repeated misses. Before relying on forced tool calls, I asked for a small proof script and used the result to guide the design. The script is at `scripts/check_forced_tool_choice.py`.

I also used Codex to help investigate and fix issues, including reproducing the draft-loss bug in the Quick Check and verifying the fix in the browser. I used Lovable to compare visual prototypes. I checked the actual student flow on desktop and mobile and used backend tests and scripted live conversations to check behaviour I couldn't reliably cover by hand.
