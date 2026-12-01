import { useCallback, useEffect, useRef, useState } from 'react'
import { getSession, streamTutorTurn, type ChatMessage, type SessionData, type TurnError } from '../lib/api'
import { navigate } from '../lib/router'
import { HttpError } from '../lib/sse'

const LEVEL_LABEL = { not_yet: 'Not yet', partly: 'Partly', secure: 'Secure' } as const

export default function SessionView({ sessionId }: { sessionId: string }) {
  const [session, setSession] = useState<SessionData | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [streamingText, setStreamingText] = useState<string | null>(null) // reply arriving now
  const [turnError, setTurnError] = useState<string | null>(null)
  const started = useRef(false)

  const load = useCallback(async () => {
    const data = await getSession(sessionId)
    setSession(data)
    return data
  }, [sessionId])

  const runTutorTurn = useCallback(async () => {
    setTurnError(null)
    setStreamingText('')
    try {
      for await (const { event, data } of streamTutorTurn(sessionId)) {
        if (event === 'token') setStreamingText((prev) => (prev ?? '') + (data as { text: string }).text)
        else if (event === 'error') setTurnError((data as TurnError).message)
      }
    } catch (err) {
      setTurnError(err instanceof HttpError && err.status === 409 ? null : 'The tutor got interrupted. Please try again.')
    }
    setStreamingText(null)
    await load().catch(() => undefined) // the server saved the reply (or the partial one)
  }, [sessionId, load])

  useEffect(() => {
    // Guard: React StrictMode runs effects twice in development.
    if (started.current) return
    started.current = true
    load()
      .then((data) => {
        if (data.status === 'active' && data.messages.length === 0) runTutorTurn() // opening question
      })
      .catch((err) =>
        setLoadError(err instanceof HttpError && err.status === 404 ? "We couldn't find that session." : "Couldn't load the session. Refresh to try again."),
      )
  }, [load, runTutorTurn])

  if (loadError) {
    return (
      <main className="page narrow">
        <p className="form-error">{loadError}</p>
        <button className="btn" onClick={() => navigate('/')}>
          Back to topics
        </button>
      </main>
    )
  }
  if (!session) return <main className="page narrow">Loading…</main>

  const last = session.messages.at(-1)
  const interrupted = streamingText === null && last?.role === 'tutor' && last.status !== 'complete'
  // Show complete messages, plus the latest one if it was cut off (older cut-off ones were retried).
  const visible = session.messages.filter((m) => m.status === 'complete' || m === last)

  return (
    <main className="page session">
      <aside className="progress card">
        <h2 className="section-title">Your progress</h2>
        <ul>
          {session.outcomes.map((o) => (
            <li key={o.id} className={`outcome level-${o.level}`} title={o.evidence ? `You said: "${o.evidence}"` : undefined}>
              <span className="pill">{LEVEL_LABEL[o.level]}</span>
              <span>{o.text}</span>
            </li>
          ))}
        </ul>
        <button className="link" onClick={() => navigate('/')}>
          ← All topics
        </button>
      </aside>

      <section className="chat">
        <h1 className="section-title">{session.subtopic_title}</h1>
        <div className="messages" aria-live="polite">
          {visible.map((m) => (
            <Bubble key={m.id} message={m} />
          ))}
          {streamingText !== null && (
            <div className="bubble tutor">
              <p>{streamingText || '…'}</p>
            </div>
          )}
        </div>

        {(interrupted || turnError) && (
          <div className="notice" role="status">
            <p>{turnError ?? 'The tutor got interrupted.'}</p>
            <button className="btn" onClick={runTutorTurn}>
              Retry
            </button>
          </div>
        )}
      </section>
    </main>
  )
}

function Bubble({ message }: { message: ChatMessage }) {
  if (message.status === 'failed' && !message.content) return null
  return (
    <div className={`bubble ${message.role} ${message.status !== 'complete' ? 'cut-off' : ''}`}>
      <p>{message.content}</p>
    </div>
  )
}
