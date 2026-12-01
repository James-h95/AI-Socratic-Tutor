import { useEffect, useState } from 'react'

type Health = {
  status: string
  tutor_model: string
  assessor_model: string
}

// M0 placeholder: proves the frontend can reach the backend.
// Replaced by the real subtopic picker / chat in later milestones.
export default function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetch('/api/health')
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.json() as Promise<Health>
      })
      .then(setHealth)
      .catch((err: Error) => setError(err.message))
  }, [])

  return (
    <main style={{ maxWidth: 640, margin: '4rem auto', padding: '0 1rem' }}>
      <h1>Socratic Tutor</h1>
      {error && <p>Backend not reachable: {error}</p>}
      {!error && !health && <p>Checking backend…</p>}
      {health && (
        <p>
          Backend {health.status} · tutor: {health.tutor_model} · assessor: {health.assessor_model}
        </p>
      )}
    </main>
  )
}
