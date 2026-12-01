// The student's identity lives in this browser (no login).
// The ID is generated here and sent to the backend, which trusts it.

const KEY = 'socratic-tutor.student'

export type StoredStudent = { id: string; name: string }

export function loadStudent(): StoredStudent | null {
  try {
    const raw = localStorage.getItem(KEY)
    return raw ? (JSON.parse(raw) as StoredStudent) : null
  } catch {
    return null
  }
}

export function saveStudent(student: StoredStudent) {
  localStorage.setItem(KEY, JSON.stringify(student))
}

export function newStudentId(): string {
  return crypto.randomUUID()
}
