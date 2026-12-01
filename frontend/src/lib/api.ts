// Typed wrappers around the backend API.
import { HttpError, postSSE } from './sse'

export type Outcome = { id: string; text: string }
export type Subtopic = { id: string; title: string; outcomes: Outcome[] }
export type Topic = { year: number; subject: string; topic: string; subtopics: Subtopic[] }

export type Level = 'not_yet' | 'partly' | 'secure'
export type OutcomeStatus = { id: string; text: string; level: Level; evidence: string }

export type ChatMessage = {
  id: number
  role: 'tutor' | 'student'
  content: string
  status: 'complete' | 'partial' | 'failed'
  created_at: string
}

export type SessionData = {
  id: string
  status: 'active' | 'completed' | 'stopped'
  student_name: string
  subtopic_id: string
  subtopic_title: string
  focus_outcome_id: string | null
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
export const streamStudentMessage = (sessionId: string, clientId: string, content: string, signal?: AbortSignal) =>
  postSSE(`/api/sessions/${sessionId}/messages`, { client_id: clientId, content }, signal)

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
  updated_at: string
}

export const listSessions = (studentId: string) => call<SessionListItem[]>(`/api/students/${studentId}/sessions`)
