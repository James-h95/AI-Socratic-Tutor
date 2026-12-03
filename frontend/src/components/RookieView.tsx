import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import {
  getRookie,
  startRookieAttempt,
  streamRookieMessage,
  streamRookieTurn,
  type Labels,
  type RookieData,
  type RookieMessage,
  type StarEvent,
  type TurnError,
} from '../lib/api'
import { navigate } from '../lib/router'
import { HttpError, type SSEEvent } from '../lib/sse'
import Composer from './Composer'
import LabelFix from './LabelFix'
import PatPortrait from './PatPortrait'
import { patPose } from '../lib/patPose'
import { StarsPanel, StarRating } from './Stars'

// Teach the Rookie: an optional challenge after a completed session (D19).
export default function RookieView({ sessionId }: { sessionId: string }) {
  const [data, setData] = useState<RookieData | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [streamingText, setStreamingText] = useState<string | null>(null)
  const [turnError, setTurnError] = useState<string | null>(null)
  const [justEarned, setJustEarned] = useState<string | null>(null)
  const [pending, setPending] = useState<string | null>(null) // the student's message, shown while it's sent
  const [draft, setDraft] = useState('')
  const [labels, setLabels] = useState<Labels | null>(null) // "Use it" labels moved but not yet sent
  const started = useRef(false)
  const endRef = useRef<HTMLDivElement>(null)

  const load = useCallback(async () => {
    const d = await getRookie(sessionId)
    setData(d)
    return d
  }, [sessionId])

  const runTurn = useCallback(
    async (start: () => AsyncGenerator<SSEEvent>) => {
      setBusy(true)
      setTurnError(null)
      setStreamingText('')
      try {
        for await (const { event, data: payload } of start()) {
          if (event === 'star') {
            const s = payload as StarEvent
            setData((d) => (d ? { ...d, stars: s.stars } : d))
            setJustEarned(s.star)
          } else if (event === 'token') {
            setStreamingText((prev) => (prev ?? '') + (payload as { text: string }).text)
          } else if (event === 'error') {
            setTurnError((payload as TurnError).message)
          }
        }
      } catch (err) {
        if (err instanceof HttpError && err.status === 429) setTurnError('Give it a short break, then try again.')
        else if (!(err instanceof HttpError && err.status === 409)) setTurnError('Pat got interrupted. Please try again.')
      }
      setStreamingText(null)
      setPending(null)
      setBusy(false)
      return load().catch(() => null)
    },
    [load],
  )

  const runRookieTurn = useCallback(() => runTurn(() => streamRookieTurn(sessionId)), [runTurn, sessionId])

  async function startAttempt() {
    setTurnError(null)
    setLabels(null)
    try {
      await startRookieAttempt(sessionId)
      await load()
      await runRookieTurn() // the Rookie opens with its (mistaken) belief
    } catch {
      setTurnError("Couldn't start the challenge. Please try again.")
    }
  }

  function teach(text: string, pasted: boolean) {
    setPending(text)
    // In the "Use it" activity, send the labels on screen with the explanation (D26).
    const attempt = data?.attempt
    const sent = data?.activity && attempt?.stage === 'apply' ? (labels ?? attempt.activity_answer ?? data.activity.start) : undefined
    runTurn(() => streamRookieMessage(sessionId, crypto.randomUUID(), text, pasted, sent))
  }

  useEffect(() => {
    if (started.current) return
    started.current = true
    load()
      .then((d) => {
        // An attempt was started but the Rookie never spoke (e.g. reload): let it open now.
        if (d.available && d.attempt && d.attempt.messages.length === 0 && !d.reply_in_progress) runRookieTurn()
      })
      .catch(() => setLoadError("Couldn't load the challenge. Refresh to try again."))
  }, [load, runRookieTurn])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [data?.attempt?.messages.length, streamingText, pending])

  useEffect(() => {
    if (!justEarned) return
    const timer = setTimeout(() => setJustEarned(null), 2500)
    return () => clearTimeout(timer)
  }, [justEarned])

  if (loadError) return <Message text={loadError} sessionId={sessionId} />
  if (!data) return <main className="page narrow">Loading…</main>
  if (!data.available) return <Message text="Finish every goal in the session first to unlock the Rookie." sessionId={sessionId} />

  const attempt = data.attempt
  // The activity appears once Pat is convinced, beside Pat's current line, and stays (locked) when done.
  const activity = data.activity && (attempt?.stage === 'apply' || attempt?.stage === 'done') ? data.activity : null
  const activityPanel = activity && (
    <LabelFix
      activity={activity}
      labels={labels ?? attempt?.activity_answer ?? activity.start}
      onChange={setLabels}
      locked={busy || attempt?.stage === 'done'}
    />
  )
  const messages = attempt?.messages ?? []
  const complete = messages.filter((m) => m.status === 'complete')
  const last = messages.at(-1)
  const done = attempt?.stage === 'done'
  const interrupted = !busy && !!attempt && (last?.role === 'rookie' ? last.status !== 'complete' : complete.at(-1)?.role === 'student')
  const studentsTurn = !busy && !done && complete.at(-1)?.role === 'rookie'
  const visible = messages.filter((m) => m.status === 'complete' || m === last)
  const pose = patPose({
    hasAttempt: !!attempt,
    busy,
    stage: attempt?.stage,
    justEarned,
    // Count the reply being sent too: it isn't saved until Pat has answered it.
    studentReplies: complete.filter((m) => m.role === 'student').length + (pending ? 1 : 0),
  })
  // The portrait sits beside Pat's *current* line: the reply being written, else Pat's latest message.
  const currentPatId =
    streamingText !== null ? null : visible.filter((m) => m.role === 'rookie' && !(m.status === 'failed' && !m.content)).at(-1)?.id

  return (
    <main className="page session">
      <aside className="progress card">
        <h2 className="section-title">
          Your stars <StarRating count={data.stars.count} />
        </h2>
        <StarsPanel stars={data.stars} justEarned={justEarned} />
        <p className="star-note">Stars you've earned are kept, even if you try again.</p>
        <button className="link" onClick={() => navigate(`/session/${sessionId}`)}>
          ← Back to the session
        </button>
      </aside>

      <section className="chat">
        <div className="chat-header">
          <div className="section-title">
            <p className="kicker">
              {data.topic_title} · {data.subtopic_title}
            </p>
            <h1>Teach the Rookie</h1>
          </div>
          {attempt && !busy && messages.length > 1 && (
            <button className="btn secondary" onClick={startAttempt}>
              Start over
            </button>
          )}
        </div>

        {!attempt ? (
          <div className="pat-row">
            <PatPortrait pose={pose} />
            <div className="card intro">
              <p>
                Pat is a classmate who's got something mixed up. Can you set them straight? Explain it in your own words to
                earn the other two stars. It's optional, and you can try as many times as you like.
              </p>
              <button className="btn" onClick={startAttempt}>
                Meet the Rookie
              </button>
            </div>
          </div>
        ) : (
          <div className="messages" aria-live="polite">
            {visible.map((m) =>
              m.id === currentPatId ? (
                <div className="pat-row" key={m.id}>
                  <PatPortrait pose={pose} />
                  <Bubble message={m}>{activityPanel}</Bubble>
                </div>
              ) : (
                <Bubble key={m.id} message={m} />
              ),
            )}
            {pending && (
              <div className="bubble student">
                <p>{pending}</p>
              </div>
            )}
            {streamingText !== null && (
              <div className="pat-row">
                <PatPortrait pose={pose} />
                <div className="bubble rookie">
                  <span className="speaker">Pat</span>
                  <p>{streamingText || <span className="thinking">Pat is thinking…</span>}</p>
                  {activityPanel}
                </div>
              </div>
            )}
            <div ref={endRef} />
          </div>
        )}

        {(interrupted || turnError) && (
          <div className="notice" role="status">
            <p>{turnError ?? 'Pat got interrupted.'}</p>
            {interrupted && (
              <button className="btn" onClick={runRookieTurn}>
                Retry
              </button>
            )}
          </div>
        )}

        {done ? (
          <div className="card done">
            <h2>Pat gets it now, thanks to you!</h2>
            <div className="actions">
              <button className="btn" onClick={() => navigate(`/session/${sessionId}/summary`)}>
                See parent summary
              </button>
              <button className="btn secondary" onClick={startAttempt}>
                Try again
              </button>
            </div>
          </div>
        ) : (
          attempt && <Composer disabled={!studentsTurn} onSend={teach} text={draft} onTextChange={setDraft} />
        )}
      </section>
    </main>
  )
}

function Bubble({ message, children }: { message: RookieMessage; children?: ReactNode }) {
  if (message.status === 'failed' && !message.content) return null
  const isRookie = message.role === 'rookie'
  return (
    <div className={`bubble ${isRookie ? 'rookie' : 'student'} ${message.status !== 'complete' ? 'cut-off' : ''}`}>
      {isRookie && <span className="speaker">Pat</span>}
      <p>{message.content}</p>
      {children}
    </div>
  )
}

function Message({ text, sessionId }: { text: string; sessionId: string }) {
  return (
    <main className="page narrow">
      <p>{text}</p>
      <button className="btn" onClick={() => navigate(`/session/${sessionId}`)}>
        Back to the session
      </button>
    </main>
  )
}
