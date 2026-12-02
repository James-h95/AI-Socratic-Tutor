import { useEffect, useState, type FormEvent } from 'react'
import { createSession, getTopic, listSessions, upsertStudent, type SessionListItem, type Topic } from '../lib/api'
import { navigate } from '../lib/router'
import { loadStudent, newStudentId, saveStudent, type StoredStudent } from '../lib/student'
import { timeAgo } from '../lib/time'
import { RookieButton } from './RookieOffer'
import { StarRating } from './Stars'

// Step 1: ask for a first name (once per browser).
// Step 2: a tutor greeting bubble with the subtopics as chips.
export default function Home() {
  const [student, setStudent] = useState<StoredStudent | null>(loadStudent())
  const [editingName, setEditingName] = useState(false)

  if (!student || editingName) {
    return (
      <NameForm
        initial={student?.name ?? ''}
        onDone={(s) => {
          setStudent(s)
          setEditingName(false)
        }}
      />
    )
  }
  return <SubtopicPicker student={student} onChangeName={() => setEditingName(true)} />
}

function NameForm({ initial, onDone }: { initial: string; onDone: (s: StoredStudent) => void }) {
  const [name, setName] = useState(initial)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    const trimmed = name.trim()
    if (!trimmed) return setError('Type your first name to start.')
    setSaving(true)
    setError(null)
    try {
      const student = { id: loadStudent()?.id ?? newStudentId(), name: trimmed }
      await upsertStudent(student.id, student.name)
      saveStudent(student)
      onDone(student)
    } catch {
      setError("Couldn't save your name. Check your connection and try again.")
    } finally {
      setSaving(false)
    }
  }

  return (
    <main className="page narrow">
      <h1 className="section-title">Science tutor</h1>
      <form className="card" onSubmit={submit}>
        <label htmlFor="name">What's your first name?</label>
        <input
          id="name"
          value={name}
          maxLength={40}
          autoComplete="given-name"
          onChange={(e) => setName(e.target.value)}
        />
        {error && <p className="form-error">{error}</p>}
        <button className="btn" disabled={saving}>
          {saving ? 'Saving…' : "Let's go"}
        </button>
      </form>
    </main>
  )
}

function SubtopicPicker({ student, onChangeName }: { student: StoredStudent; onChangeName: () => void }) {
  const [topic, setTopic] = useState<Topic | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [starting, setStarting] = useState<string | null>(null)
  const [sessions, setSessions] = useState<SessionListItem[]>([])

  useEffect(() => {
    getTopic()
      .then(setTopic)
      .catch(() => setError("Couldn't load the topics. Refresh the page to try again."))
    listSessions(student.id)
      .then(setSessions)
      .catch(() => setSessions([])) // the list is a convenience; picking a topic still works
  }, [student.id])

  const inProgress = new Set(sessions.filter((s) => s.status === 'active').map((s) => s.subtopic_id))

  async function start(subtopicId: string) {
    setStarting(subtopicId)
    setError(null)
    try {
      const session = await createSession(student.id, subtopicId)
      navigate(`/session/${session.id}`)
    } catch {
      setError("Couldn't start the session. Please try again.")
      setStarting(null)
    }
  }

  return (
    <main className="page narrow">
      <h1 className="section-title">{topic ? `${topic.subject}: ${topic.topic}` : 'Science tutor'}</h1>
      <div className="bubble tutor">
        <p>Hi {student.name}! What would you like to explore today?</p>
        {topic && (
          <div className="chips">
            {topic.subtopics.map((s) => (
              <button key={s.id} className="chip" disabled={starting !== null} onClick={() => start(s.id)}>
                {starting === s.id ? 'Starting…' : s.title}
                {inProgress.has(s.id) && starting !== s.id && <span className="chip-note"> · continue</span>}
              </button>
            ))}
          </div>
        )}
      </div>
      {error && <p className="form-error">{error}</p>}
      {sessions.length > 0 && <SessionList sessions={sessions} />}
      <button className="link" onClick={onChangeName}>
        Not {student.name}? Change name
      </button>
    </main>
  )
}

function SessionList({ sessions }: { sessions: SessionListItem[] }) {
  return (
    <section className="session-list">
      <h2 className="section-title">Your sessions</h2>
      <ul>
        {sessions.map((s) => {
          const active = s.status === 'active'
          return (
            <li key={s.id} className="card session-item">
              <div>
                <strong>{s.subtopic_title}</strong> {s.status === 'completed' && <StarRating count={s.stars} />}
                <span className="session-meta">
                  {s.secure_count} of {s.outcome_count} secure · {active ? 'in progress' : s.status === 'completed' ? 'finished' : 'ended'} ·{' '}
                  {timeAgo(s.updated_at)}
                </span>
              </div>
              <div className="session-actions">
                {s.rookie_available && <RookieButton sessionId={s.id} stars={s.stars} />}
                <button
                  className={active ? 'btn' : 'btn secondary'}
                  onClick={() => navigate(active ? `/session/${s.id}` : `/session/${s.id}/summary`)}
                >
                  {active ? 'Continue' : 'See summary'}
                </button>
              </div>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
