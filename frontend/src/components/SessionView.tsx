import { useCallback, useEffect, useRef, useState } from 'react'
import {
  endSession,
  getSession,
  streamStudentMessage,
  streamTutorTurn,
  type AssessmentEvent,
  type ChatActivityData,
  type ChatMessage,
  type DoneEvent,
  type SessionData,
  type TurnError,
} from '../lib/api'
import { navigate } from '../lib/router'
import { HttpError, type SSEEvent } from '../lib/sse'
import { unlockAudio } from '../lib/chime'
import ChatActivity, { ActivityReview } from './ChatActivity'
import Composer from './Composer'
import ProgressPanel from './ProgressPanel'
import QuickCheck from './QuickCheck'
import TopicComplete from './TopicComplete'

export default function SessionView({ sessionId }: { sessionId: string }) {
  const [session, setSession] = useState<SessionData | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false) // a turn is in progress
  const [streamingText, setStreamingText] = useState<string | null>(null) // tutor reply arriving now
  const [turnError, setTurnError] = useState<string | null>(null)
  const [retryAt, setRetryAt] = useState<number | null>(null)
  const [justSecured, setJustSecured] = useState<string | null>(null) // outcome id to celebrate
  const [justCompleted, setJustCompleted] = useState(false) // this page's turn finished the topic: celebrate
  const draftKey = `tutor-draft:${sessionId}`
  const [draft, setDraft] = useState(() => {
    try {
      return sessionStorage.getItem(draftKey) ?? ''
    } catch {
      return ''
    }
  })
  // The in-chat activity's state (D27): open or not, and what was tapped. Kept like the draft, so a
  // reload restores it. `activity` is the id it belongs to, so state from another goal is ignored.
  const lookKey = `tutor-activity:${sessionId}`
  const [look, setLook] = useState<Look>(() => {
    try {
      return { ...NO_LOOK, ...JSON.parse(sessionStorage.getItem(lookKey) ?? '{}') }
    } catch {
      return NO_LOOK
    }
  })
  const draftBox = useRef<HTMLTextAreaElement>(null)
  const choiceStarter = useRef('')
  const started = useRef(false)
  const endRef = useRef<HTMLDivElement>(null)

  function updateDraft(text: string) {
    setDraft(text)
    try {
      if (text) sessionStorage.setItem(draftKey, text)
      else sessionStorage.removeItem(draftKey)
    } catch {
      // The student can still type when browser storage is unavailable.
    }
  }

  function updateLook(next: Look) {
    setLook(next)
    try {
      if (next.activity) sessionStorage.setItem(lookKey, JSON.stringify(next))
      else sessionStorage.removeItem(lookKey)
    } catch {
      // Without storage the activity still works; it just won't survive a reload.
    }
  }

  function focusDraft() {
    requestAnimationFrame(() => {
      const box = draftBox.current
      if (!box || box.disabled) return
      box.focus()
      box.setSelectionRange(box.value.length, box.value.length)
    })
  }

  function explainChoice(label: string) {
    if (!draft.trim() || draft === choiceStarter.current) {
      choiceStarter.current = `I picked "${label}" because `
      updateDraft(choiceStarter.current)
    }
    focusDraft()
  }

  const load = useCallback(async () => {
    const data = await getSession(sessionId)
    setSession(data)
    return data
  }, [sessionId])

  /** Read one turn's SSE events and update the screen as they arrive. */
  const consume = useCallback(async (events: AsyncGenerator<SSEEvent>) => {
    for await (const { event, data } of events) {
      if (event === 'assessment') {
        const a = data as AssessmentEvent
        setSession((s) => (s ? { ...s, outcomes: a.outcomes, focus_outcome_id: a.focus_outcome_id } : s))
        if (a.just_secured) setJustSecured(a.just_secured)
      } else if (event === 'token') {
        setStreamingText((prev) => (prev ?? '') + (data as { text: string }).text)
      } else if (event === 'error') {
        const error = data as TurnError
        if (error.kind === 'refusal') setStreamingText(null)
        setTurnError(error.message)
      } else if (event === 'done') {
        const status = (data as DoneEvent).session_status
        setSession((s) => (s ? { ...s, status } : s))
        if (status === 'completed') setJustCompleted(true)
      }
    }
  }, [])

  const runTurn = useCallback(
    async (start: () => AsyncGenerator<SSEEvent>) => {
      setBusy(true)
      setTurnError(null)
      setStreamingText('')
      let rateLimited = false
      try {
        await consume(start())
      } catch (err) {
        if (err instanceof HttpError && err.status === 429) {
          rateLimited = true
          if (err.retryAfter > 0) setRetryAt(Date.now() + err.retryAfter * 1000)
          setTurnError('Give the tutor a short break, then try again.')
        } else if (!(err instanceof HttpError && err.status === 409)) {
          setTurnError('The tutor got interrupted. Please try again.')
        }
      }
      const saved = await load().catch(() => null) // show what the server saved
      setStreamingText(null)
      setBusy(false)
      return { saved, rateLimited }
    },
    [consume, load],
  )

  const runTutorTurn = useCallback(() => runTurn(() => streamTutorTurn(sessionId)), [runTurn, sessionId])

  async function sendReply(text: string, pasted: boolean) {
    unlockAudio() // pressing Send counts as a user gesture, so the finishing chime may play later
    choiceStarter.current = ''
    const clientId = crypto.randomUUID()
    const pendingId = -Date.now()
    const sentBefore = studentMessageCount(session)
    // Send what they tapped in the activity along with their words (D27).
    const activity = session?.activity
    const tapped = activity && look.activity === activity.id && look.open ? activity.features.find((f) => f.id === look.picked) : undefined
    // Show the student's message straight away; the reload after the turn replaces it with the saved one.
    const pending: ChatMessage = {
      id: pendingId, role: 'student', content: text, status: 'complete',
      activity: tapped ? activity!.id : '', observation: tapped?.label ?? '', created_at: '',
    }
    setSession((s) => (s ? { ...s, messages: [...s.messages, pending] } : s))
    const { saved, rateLimited } = await runTurn(() => streamStudentMessage(sessionId, clientId, text, pasted, tapped?.id))
    if (look.activity && saved && studentMessageCount(saved) > sentBefore) updateLook(NO_LOOK)
    // If the message never reached the server, give the text back so it isn't lost.
    if (rateLimited || (saved && studentMessageCount(saved) === sentBefore)) {
      if (!saved) setSession((s) => s ? { ...s, messages: s.messages.filter((m) => m.id !== pendingId) } : s)
      updateDraft(text)
      focusDraft()
      if (!rateLimited) setTurnError("Your message didn't send. Check your connection and try again.")
    }
  }

  async function endNow() {
    if (!window.confirm("Finish this topic for now? You'll get a summary to show your parent.")) return
    try {
      await endSession(sessionId)
      navigate(`/session/${sessionId}/summary`)
    } catch {
      setTurnError("Couldn't end the session. Please try again.")
    }
  }

  useEffect(() => {
    if (retryAt === null) return
    const timer = setTimeout(() => {
      setRetryAt(null)
      setTurnError('You can try again now.')
    }, Math.max(0, retryAt - Date.now()))
    return () => clearTimeout(timer)
  }, [retryAt])

  useEffect(() => {
    // Guard: React StrictMode runs effects twice in development.
    if (started.current) return
    started.current = true
    load()
      .then((data) => {
        // Opening question, unless one is already being written (e.g. this page was reloaded).
        if (data.status === 'active' && !data.superseded && data.messages.length === 0 && !data.reply_in_progress) runTutorTurn()
      })
      .catch((err) =>
        setLoadError(
          err instanceof HttpError && err.status === 404 ? "We couldn't find that session." : "Couldn't load the session. Refresh to try again.",
        ),
      )
  }, [load, runTutorTurn])

  // Reloaded while the tutor was replying (here or in another tab): the reply is still being
  // written on the server. Check again every 2 s until it's saved, instead of offering Retry.
  const waiting = !!session?.reply_in_progress && !session.superseded && !busy
  useEffect(() => {
    if (!waiting) return
    const timer = setTimeout(() => load().catch(() => undefined), 2000)
    return () => clearTimeout(timer)
  }, [waiting, session, load])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [session?.messages.length, streamingText])

  useEffect(() => {
    if (!justSecured) return
    const timer = setTimeout(() => setJustSecured(null), 2500)
    return () => clearTimeout(timer)
  }, [justSecured])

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

  const complete = session.messages.filter((m) => m.status === 'complete')
  const last = session.messages.at(-1)
  const active = session.status === 'active' && !session.superseded
  // The tutor should be speaking but isn't: its last reply broke, or it never started after the student's message.
  const interrupted = active && !busy && !waiting && (!last || (last.role === 'tutor' ? last.status !== 'complete' : complete.at(-1)?.role === 'student'))
  const studentsTurn = active && !busy && !waiting && complete.at(-1)?.role === 'tutor'
  // Show complete messages, plus the latest one if it was cut off (older cut-off ones were retried).
  const visible = session.messages.filter((m) => m.status === 'complete' || m === last)
  // The activity: under the tutor message that recommended it, otherwise as a shortcut above the
  // reply box. Always one button, and only on the goal it belongs to.
  const activity = studentsTurn && !interrupted ? session.activity : null
  const reviewedActivities = new Map(session.reviewed_activities.map((item) => [item.id, item]))
  const recommended = !!activity && complete.at(-1)?.activity === activity.id
  const lookHere = activity && look.activity === activity.id ? look : { ...NO_LOOK, activity: activity?.id ?? '' }
  const activityPanel = activity && (
    <ChatActivity
      activity={activity}
      open={lookHere.open}
      picked={lookHere.picked}
      recommended={recommended}
      onOpenChange={(open) => updateLook(open ? { ...lookHere, open: true } : NO_LOOK)}
      onPick={(picked) => updateLook({ ...lookHere, picked })}
    />
  )

  return (
    <main className="page session">
      <ProgressPanel outcomes={session.outcomes} focusId={session.focus_outcome_id} justSecured={justSecured} />

      <section className="chat">
        <div className="chat-header">
          <div className="section-title">
            <p className="kicker">{session.topic_title}</p>
            <h1>{session.subtopic_title}</h1>
          </div>
          {active && (
            <button className="btn secondary" onClick={endNow} disabled={busy}>
              End session
            </button>
          )}
        </div>
        <div className="messages" aria-live="polite">
          {visible.map((m) => (
            <Bubble key={m.id} message={m} reviewedActivity={reviewedActivities.get(m.activity)} />
          ))}
          {waiting && (
            <div className="bubble tutor">
              <p>
                <span className="thinking">The tutor is still replying…</span>
              </p>
            </div>
          )}
          {recommended && activityPanel}
          {streamingText !== null && (
            <div className="bubble tutor">
              <p>{streamingText || <span className="thinking">Thinking…</span>}</p>
            </div>
          )}
          <div ref={endRef} />
        </div>

        {(interrupted || turnError) && (
          <div className="notice" role="status">
            <p>{turnError ?? 'The tutor got interrupted.'}</p>
            {interrupted && (
              <button className="btn" onClick={runTutorTurn} disabled={retryAt !== null}>
                Retry
              </button>
            )}
          </div>
        )}

        {!recommended && activityPanel}

        {studentsTurn && !interrupted && session.quick_check && (
          <QuickCheck
            // A fresh card each turn and each goal; opened for the student when they're stuck.
            key={`${session.focus_outcome_id}-${session.messages.length}-${session.quick_check_suggested}`}
            check={session.quick_check}
            suggested={session.quick_check_suggested}
            onExplain={explainChoice}
          />
        )}

        {session.superseded ? (
          <div className="card done">
            <h2>You've already finished this topic.</h2>
            <p>This earlier chat is saved. You can find your best result under Your sessions.</p>
            <button className="btn" onClick={() => navigate('/')}>Back to topics</button>
          </div>
        ) : session.status === 'completed' ? (
          <TopicComplete session={session} celebrate={justCompleted} />
        ) : !active ? (
          <div className="card done">
            <h2>This session has ended.</h2>
            <div className="actions">
              <button className="btn" onClick={() => navigate(`/session/${sessionId}/summary`)}>
                See parent summary
              </button>
              <button className="btn secondary" onClick={() => navigate('/')}>
                Choose another topic
              </button>
            </div>
          </div>
        ) : (
          <Composer
            disabled={!studentsTurn || retryAt !== null}
            onSend={sendReply}
            text={draft}
            onTextChange={updateDraft}
            inputRef={draftBox}
          />
        )}
      </section>
    </main>
  )
}

type Look = { activity: string; open: boolean; picked: string | null }
const NO_LOOK: Look = { activity: '', open: false, picked: null }

function studentMessageCount(session: SessionData | null): number {
  return session ? session.messages.filter((m) => m.role === 'student' && m.id > 0).length : 0
}

function Bubble({ message, reviewedActivity }: { message: ChatMessage; reviewedActivity?: ChatActivityData }) {
  if (message.status === 'failed' && !message.content) return null
  return (
    <div className={`bubble ${message.role} ${message.status !== 'complete' ? 'cut-off' : ''}`}>
      {message.observation && <p className="observation">Noticed: {message.observation}</p>}
      {message.observation && reviewedActivity && <ActivityReview activity={reviewedActivity} observation={message.observation} />}
      <p>{message.content}</p>
    </div>
  )
}
