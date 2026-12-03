// Typed wrappers around the backend API.
import { HttpError, postSSE } from './sse'

export type Outcome = { id: string; text: string }
export type Subtopic = { id: string; title: string; outcomes: Outcome[] }
export type Topic = { year: number; subject: string; topic: string; subtopics: Subtopic[] }

export type Level = 'not_yet' | 'partly' | 'secure'
export type OutcomeStatus = { id: string; text: string; level: Level; evidence: string }

export type QuickCheckData = {
  question: string
  choices: { label: string; follow_up: string; view?: string | null }[] // view: optional picture hint
}

export type ChatMessage = {
  id: number
  role: 'tutor' | 'student'
  content: string
  status: 'complete' | 'partial' | 'failed'
  activity: string // tutor: the in-chat activity it recommended (D27); student: the one they used
  observation: string // student: what they tapped in it, in words
  created_at: string
}

/** Something the tutor and student look at together (D27). A tap alone never counts as progress. */
export type ChatActivityData = {
  id: string
  label: string // e.g. "Look at the onion"
  review_label: string
  view: string | null // a picture the UI knows how to draw
  look_for: string
  features: { id: string; label: string; follow_up?: string | null }[]
}

export type SessionData = {
  id: string
  status: 'active' | 'completed' | 'stopped'
  superseded: boolean
  student_name: string
  topic_title: string // e.g. "Cells"
  subtopic_id: string
  subtopic_title: string
  focus_outcome_id: string | null
  quick_check: QuickCheckData | null // optional tap-to-choose exercise for the current goal
  activity: ChatActivityData | null // next unused in-chat activity for the current goal
  reviewed_activities: ChatActivityData[]
  quick_check_suggested: boolean // missed 3 times in a row: open it for the student
  reply_in_progress: boolean // the tutor is replying right now (e.g. this page was reloaded mid-reply)
  outcomes: OutcomeStatus[]
  messages: ChatMessage[]
}

export type TurnError = { kind: string; message: string; retryable: boolean }

/** Sent before the tutor replies, once the student's message has been assessed. */
export type AssessmentEvent = {
  outcomes: OutcomeStatus[]
  focus_outcome_id: string | null
  just_secured: string | null
}

export type DoneEvent = { message_id: number; session_status: SessionData['status'] }

async function call<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  if (!res.ok) throw new HttpError(res.status, await res.text())
  return (await res.json()) as T
}

function postJSON<T>(url: string, body: unknown): Promise<T> {
  return call<T>(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export const getTopic = () => call<Topic>('/api/topic')

export const upsertStudent = (id: string, displayName: string) =>
  postJSON<{ id: string; display_name: string }>('/api/students', { id, display_name: displayName })

export const createSession = (studentId: string, subtopicId: string) =>
  postJSON<{ id: string }>('/api/sessions', { student_id: studentId, subtopic_id: subtopicId })

export const getSession = (id: string) => call<SessionData>(`/api/sessions/${id}`)

/** Stream the tutor's next message: `token` events, then `done` or `error`. */
export const streamTutorTurn = (sessionId: string, signal?: AbortSignal) =>
  postSSE(`/api/sessions/${sessionId}/tutor-turn`, {}, signal)

/** Send the student's reply: `assessment`, then `token` events, then `done` or `error`. */
/** `observation`: the feature id tapped in the current goal's in-chat activity, sent with the written reply. */
export const streamStudentMessage = (
  sessionId: string,
  clientId: string,
  content: string,
  pasted = false,
  observation?: string,
  signal?: AbortSignal,
) => postSSE(`/api/sessions/${sessionId}/messages`, { client_id: clientId, content, pasted, observation }, signal)

export const endSession = (sessionId: string) => postJSON<{ status: SessionData['status'] }>(`/api/sessions/${sessionId}/end`, {})

export type ParentSummary = {
  student_name: string
  subtopic_title: string
  status: 'completed' | 'stopped'
  date: string
  minutes: number
  student_replies: number
  outcomes: OutcomeStatus[]
  misconceptions: string[]
  needed_bigger_hint: boolean
  stars: number // 0-3
  rookie_available: boolean
  rookie_misconception: string // the mix-up they corrected when teaching the Rookie, else ''
  rookie_quote: string // their reason, in their own words
  // null if the friendly wording couldn't be written; the facts still show
  text: { headline: string; went_well: string; to_practise: string; ask_them: string } | null
}

export const getSummary = (sessionId: string) => call<ParentSummary>(`/api/sessions/${sessionId}/summary`)

export type SessionListItem = {
  id: string
  subtopic_id: string
  subtopic_title: string
  status: SessionData['status']
  secure_count: number
  outcome_count: number
  stars: number // 0-3
  preferred: boolean
  rookie_available: boolean
  updated_at: string
}

export const listSessions = (studentId: string) => call<SessionListItem[]>(`/api/students/${studentId}/sessions`)

// --- Teach the Rookie (optional challenge after a completed session) ---

export type Star = { earned: boolean; quote: string; feedback: string }
export type Stars = { count: number; understand: Star; teach: Star; use: Star }
export type RookieStage = 'convince' | 'apply' | 'done'
export type RookieMessage = { id: number; role: 'rookie' | 'student'; content: string; status: ChatMessage['status'] }

export type Labels = Record<string, string> // slot id -> label

/** The "Use it" activity (D26): Pat's mixed-up labels to fix. The answer stays on the server. */
export type RookieActivity = {
  mode: 'swap' | 'choose' // swap two labels, or pick one of `options` for each slot
  options: string[]
  diagram: string | null // a picture the UI knows how to draw, e.g. "plant-cell"
  question: string
  slots: { id: string; name: string; view: string | null }[]
  start: Labels
}

export type RookieData = {
  topic_title: string
  subtopic_title: string
  available: boolean
  stars: Stars // best across every attempt
  attempt: { id: number; stage: RookieStage; messages: RookieMessage[]; activity_answer: Labels | null } | null
  activity: RookieActivity | null // only some subtopics have one
  reply_in_progress: boolean
}

export type StarEvent = { star: 'teach' | 'use'; quote: string; feedback: string; stage: RookieStage; stars: Stars }

export const getRookie = (sessionId: string) => call<RookieData>(`/api/sessions/${sessionId}/rookie`)

export const startRookieAttempt = (sessionId: string) =>
  postJSON<{ id: number; stage: RookieStage }>(`/api/sessions/${sessionId}/rookie/attempts`, {})

/** The Rookie's next message (its opening, or a retry): `token` events, then `done` or `error`. */
export const streamRookieTurn = (sessionId: string) => postSSE(`/api/sessions/${sessionId}/rookie/turn`, {})

/**
 * Teach the Rookie: `star` (if one is earned), then `token` events, then `done` or `error`.
 * In the "Use it" activity, `labels` are the labels on screen when the student pressed Send.
 */
export const streamRookieMessage = (sessionId: string, clientId: string, content: string, pasted = false, labels?: Labels) =>
  postSSE(`/api/sessions/${sessionId}/rookie/messages`, { client_id: clientId, content, pasted, activity_answer: labels })
