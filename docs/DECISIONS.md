# Decisions log

Format: date · decision · why · alternatives considered.

---

## 2026-11-27 · D1 · Separate assessor call, not a tool call from the tutor

**Decision.** The tutor (`TUTOR_MODEL`, Sonnet) streams plain prose only. After the reply finishes, a second call to `ASSESSOR_MODEL` (Haiku) returns the per-turn structured data using structured outputs (`output_config.format` / `messages.parse`). The result is sent to the browser as the `assessment` SSE event and persisted.

**Why.**
- Claude Sonnet 5.5 rejects forced `tool_choice` (`any` / `tool`) with a 400: *"tool_choice: type "tool" and "any" are not supported for this model."* Source: Claude docs, "Define tools → Forcing tool use" table, and the Claude Sonnet 5.5 migration guide (`platform.claude.com/docs/en/models/sonnet-5-5/migration-guide`). Proof script: `scripts/check_forced_tool_choice.py`. **Verified 2026-12-01:** `claude-sonnet-5-5` rejected `any` and `tool` with that exact 400 and accepted `auto`; `claude-haiku-5-5` accepted all three. With only `tool_choice: auto` the tutor *may* skip the call, so requirement 4 ("every tutor turn returns structured data") would depend on the prompt being obeyed.
- Separation keeps the streamed text clean (no JSON in the student's view), means the judge is not the same call as the teacher, and lets each prompt be tested independently.
- James's position: the separate assessor stands **even if** forced tool calls were allowed. The docs point is supporting evidence, not the deciding reason.

**Cost.** One extra (cheap) model call per turn; ~1 s of latency *after* the reply has finished streaming, so the student doesn't wait on it. The tutor's next turn depends on the assessor result, so the two calls are sequential per turn.

**Alternatives.** (a) Tutor ends with an `auto` tool call + `strict: true` + retry if missing — unreliable, and retrying means a second call anyway. (b) Tutor returns the whole reply as structured JSON — breaks streaming of readable prose.

---

## 2026-11-27 · D2 · Server picks the target outcome; assessor judges that outcome

**Decision.** Before each tutor turn the server picks the **target outcome = first outcome in the subtopic (file order) that is not yet secure**, and passes it into the tutor prompt. The assessor judges the student's understanding of **that** outcome. The stored `outcome_id` on each assessment is the target outcome.

**Why.** Deterministic, testable, and easy to explain: "the tutor works through the outcomes in order". Keeps the model from drifting between outcomes or declaring progress on one it isn't working on.

**Trade-off.** If a student spontaneously shows understanding of a *later* outcome, that evidence is not credited until the tutor reaches it. Acceptable: subtopics have ≤ 2 outcomes.

**Alternatives.** Let the tutor/assessor choose the outcome each turn (more flexible, harder to test, can loop).

---

## 2026-11-27 · D3 · "Secure" is sticky for the end condition; every assessment is still logged

**Decision.** Every assessor result is stored as an `OutcomeAssessment` row (append-only). For the **progress panel and end condition**, an outcome counts as secure once any assessment has marked it secure (with valid evidence, see D4). A later lower rating does not un-secure it. The parent summary **does** read the full history and can mention regressions (e.g. "was secure on X, then mixed up the cell wall and membrane again").

**Why.** Without stickiness the end point can move away from the student, and a single sloppy answer late in a session can erase earned progress. Keeping the full log keeps the information honest for the parent.

**Alternatives.** Status = latest assessment (James's original draft) — simpler, but the session can oscillate and never end.

---

## 2026-11-27 · D4 · "Secure" requires verified evidence from the student's own words

**Decision.** The assessor schema requires an `evidence` quote when `level = secure`. The server validates it before accepting `secure`; if validation fails the level is **downgraded to `partly`** (and the downgrade is recorded). Validation:
1. **Normalise** both the quote and the student's messages: lower-case, collapse whitespace, strip punctuation, normalise quotes/apostrophes.
2. **Fuzzy match** the quote against the student's messages in this session (stdlib `difflib.SequenceMatcher`, best-matching window, threshold tuned in tests ~0.85). Exact match not required, so small paraphrases or typo fixes by the assessor still pass.
3. **Reject agreement-only evidence**: after normalisation, if the quote is only short agreement/filler tokens ("yes", "ok", "yeah i think so", "sure", "true"…) or under a minimum content-word count, reject.
4. **Reject echoes of the tutor**: if the quote is mostly copied from the immediately preceding tutor message(s) (high fuzzy overlap with tutor text), reject — the student repeating the tutor's words isn't understanding.

The UI shows the accepted evidence quote for each secure outcome (on hover/expand in the progress panel).

**Why.** Requirement 4 asks for the model's judgement; a deterministic server check stops the most common false positives (model is generous, student just said "yes"). It's unit-testable without an LLM.

**Alternatives.** Trust the model's label (simplest, overly generous); exact substring match (brittle against minor paraphrase); a second LLM verification call (costly, not deterministic).

---

## 2026-11-27 · D5 · Assessor also returns `attempt: correct | incorrect | none`

**Decision.** In addition to `outcome_id`, `level`, `evidence`, and `misconceptions_shown`, the assessor returns `attempt`: whether the student's latest message was a `correct` attempt, an `incorrect` attempt, or `none` (no attempt: a question, "idk", off-topic, "just tell me").

**Why.** Feeds a hint ladder later (optional "wrong three times in a row" behaviour): the server can count consecutive `incorrect`/`none` attempts and tell the tutor to give a more concrete scaffold. Distinguishing `none` from `incorrect` matters: "I don't know" and a wrong answer need different help.

---

## 2026-11-27 · D6 · Data model adjustments to James's draft

- **Student identity:** random anon ID generated in the browser and stored in `localStorage` is the identity; `display_name` is for display only (two students called "Sam" must not collide).
- **`OutcomeAssessment` gains:** `misconceptions_shown` (JSON list of misconception strings from the topic file), `attempt` (D5), `evidence_accepted` / original level, so downgrades under D4 are visible.
- **`Message` gains `client_id`** (UUID from the browser, unique per session) so retries are idempotent: a retry regenerates the tutor reply for the same student message instead of creating a duplicate.
- Partial-stream failures: tutor message saved with `status=partial`; UI shows "Tutor got interrupted — Retry".

---

## 2026-11-27 · D7 · Context strategy: last N turns + outcome statuses

**Decision.** Send the last ~30 turns plus a server-built block with the target outcome, current statuses, and recent misconceptions. Use prompt caching on the stable system prompt. No running summary for now.

**Why.** Subtopics have ≤ 2 outcomes, so sessions are short; the full transcript fits easily. A rolling summary adds an extra model call and a failure mode for little benefit. Revisit if evals show long sessions degrading.

---

## 2026-11-27 · D8 · "Never give the answer" is enforced by the prompt, caught after the fact

**Decision.** The tutor prompt is the primary guard. The assessor additionally flags if the tutor's reply gave the answer away; flagged turns are logged and the next tutor turn is steered. The `evals/` script measures leakage rate against adversarial students.

**Why / honest limit.** A pre-send check would require buffering the whole reply, defeating requirement 2 (streaming). So the prompt is the only *preventive* control; everything else detects and corrects.

---

## 2026-11-27 · D9 · Deployment shape: one service serves API + built frontend

**Decision (proposed, confirmed in M1).** Django serves the built React app (WhiteNoise) and the API from one origin.

**Why.** One deploy, no CORS, one less proxy that could buffer SSE. Host candidate: Railway or paid Render (Render free tier cold-starts ~50 s and its free Postgres expires after 30 days, a risk if reviewers open the app late).

**Alternatives.** Frontend on Vercel/Netlify + separate backend (CDN, but CORS + two deploys + possible SSE buffering at rewrites).

---

## 2026-11-27 · D10 · Part 2 scope: one main feature + one small feature

**Decision.** The brief's intro says "ship two features of your own choosing"; Part 2 describes one feature plus the struggling-student fix. Plan M8 as **one main feature + one small feature**, both chosen from Valearnis findings. The M9 struggling-student fix is separate.

**Why.** Covers both readings of the brief.

---

## 2026-12-01 · D11 · Streaming setup (M1)

**Decision.**
- `tutor/llm.py` is the only module that imports the Anthropic SDK. It yields `TextDelta` / `ReplyFinished` items and turns SDK exceptions into one `LLMError(kind, retryable)`. Tests replace `llm.stream_reply` with fakes.
- Async Ninja view returns `StreamingHttpResponse` of SSE events (`token`* then `done`, or `error`) under uvicorn. Headers `Cache-Control: no-cache`, `X-Accel-Buffering: no`; no gzip middleware.
- Tutor call: `output_config.effort = low` (env `TUTOR_EFFORT`), `max_tokens = 2048` (env `TUTOR_MAX_TOKENS`), SDK timeout 60 s with 2 automatic retries before the stream starts.
- `stop_reason == "refusal"` becomes an `error` event with a calm message. The server-side fallback model is deferred to M6.
- Frontend reads SSE from a `fetch` POST with its own small parser (`frontend/src/lib/sse.ts`) that handles events split across chunks.
- Deploy: multi-stage `Dockerfile` (Node builds `frontend/dist`, Python serves it with WhiteNoise plus a catch-all `index.html` route). Host: Railway.

**Measured locally (2026-12-01, Sonnet 5.5, effort low):** first word after 0.8–2.3 s; a ~100-word reply finishes in 2–4 s. Chunks arrive spread out over time, so nothing buffers the stream locally. Still to confirm on Railway (the go/no-go).

**Why.** Low effort keeps the silent thinking pause short; the tutor's job is guided questions, not deep reasoning. The low `max_tokens` is a per-call cost cap for a public endpoint. One module owning the SDK makes failure handling (M6) and mocking (M7) one-place changes.

**Alternatives.** Default effort (`high` on Sonnet 5.5): longer pause before the first word. `EventSource`: GET only, so the message would go in the URL. A separate frontend host: CORS plus another proxy that might buffer the stream.
