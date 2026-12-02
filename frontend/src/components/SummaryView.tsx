import { useEffect, useState } from 'react'
import { getSummary, type ParentSummary } from '../lib/api'
import { navigate } from '../lib/router'
import { HttpError } from '../lib/sse'
import { RookieButton } from './RookieOffer'
import { StarRating } from './Stars'

const LEVEL = {
  secure: { mark: '✓', label: 'Understood' },
  partly: { mark: '◐', label: 'Partly' },
  not_yet: { mark: '○', label: 'Not yet' },
} as const

const QUOTE_WORDS = 25 // keep the card a 30-second read

function shorten(quote: string): string {
  const words = quote.split(/\s+/)
  return words.length <= QUOTE_WORDS ? quote : words.slice(0, QUOTE_WORDS).join(' ') + '…'
}

// A light, printable report card for a parent (readable in ~30 seconds).
export default function SummaryView({ sessionId }: { sessionId: string }) {
  const [summary, setSummary] = useState<ParentSummary | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getSummary(sessionId)
      .then(setSummary)
      .catch((err) =>
        setError(
          err instanceof HttpError && err.status === 409
            ? 'This session is still going. Finish it first to see the summary.'
            : "Couldn't load the summary. Refresh to try again.",
        ),
      )
  }, [sessionId])

  return (
    <main className="report-page">
      <article className="report">
        {error && (
          <>
            <p>{error}</p>
            <button className="btn" onClick={() => navigate(`/session/${sessionId}`)}>
              Back to the session
            </button>
          </>
        )}
        {!error && !summary && <p>Writing the summary…</p>}
        {summary && <ReportCard summary={summary} />}
      </article>
      {summary && (
        <div className="report-actions">
          {summary.rookie_available && <RookieButton sessionId={sessionId} stars={summary.stars} />}
          <button className={summary.rookie_available ? 'btn secondary' : 'btn'} onClick={() => window.print()}>
            Print
          </button>
          <button className="btn secondary" onClick={() => navigate('/')}>
            Back to topics
          </button>
        </div>
      )}
    </main>
  )
}

function ReportCard({ summary: s }: { summary: ParentSummary }) {
  const date = new Date(s.date).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })
  return (
    <>
      <header>
        <p className="report-kicker">Session summary for a parent</p>
        <h1>
          {s.student_name} · {s.subtopic_title}
        </h1>
        <p className="report-meta">
          {date} · {s.minutes} min · {s.student_replies} {s.student_replies === 1 ? 'reply' : 'replies'} ·{' '}
          {s.status === 'completed' ? 'Finished every goal' : 'Ended early'}
          {s.status === 'completed' && (
            <>
              {' · '}
              <StarRating count={s.stars} />
            </>
          )}
        </p>
      </header>

      {s.text && <p className="report-headline">{s.text.headline}</p>}

      <h2>Goals</h2>
      <ul className="report-goals">
        {s.outcomes.map((o) => (
          <li key={o.id} className={`goal-${o.level}`}>
            <span className="goal-mark" aria-hidden="true">
              {LEVEL[o.level].mark}
            </span>
            <span>
              <strong>{LEVEL[o.level].label}:</strong> {o.text}
              {o.level === 'secure' && o.evidence && <em className="report-quote">In their words: “{shorten(o.evidence)}”</em>}
            </span>
          </li>
        ))}
      </ul>

      {s.rookie_quote && (
        <>
          <h2>Taught a classmate</h2>
          <p>
            They corrected the mix-up “{s.rookie_misconception}”, explaining: <em>“{shorten(s.rookie_quote)}”</em>
          </p>
        </>
      )}

      {s.text ? (
        <>
          <h2>Went well</h2>
          <p>{s.text.went_well}</p>
          <h2>To practise</h2>
          <p>{s.text.to_practise}</p>
          <h2>Ask them tonight</h2>
          <p className="report-ask">“{s.text.ask_them}”</p>
        </>
      ) : (
        s.misconceptions.length > 0 && (
          <>
            <h2>Worth revisiting</h2>
            <ul>
              {s.misconceptions.map((m) => (
                <li key={m}>They thought at one point: “{m}”</li>
              ))}
            </ul>
          </>
        )
      )}
    </>
  )
}
