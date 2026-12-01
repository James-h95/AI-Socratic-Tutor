import { useState } from 'react'
import { HttpError, postSSE } from './lib/sse'

type DoneData = { stop_reason: string; first_token_ms: number | null; total_ms: number }
type ErrorData = { kind: string; message: string; retryable: boolean }
type Status = 'idle' | 'streaming' | 'done' | 'error'

// M1 streaming spike: send one message, watch the reply stream in.
// Replaced by the real subtopic picker / chat from M2 onwards.
export default function App() {
  const [message, setMessage] = useState('What is a cell?')
  const [reply, setReply] = useState('')
  const [status, setStatus] = useState<Status>('idle')
  const [timing, setTiming] = useState<DoneData | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function send() {
    setReply('')
    setTiming(null)
    setError(null)
    setStatus('streaming')
    try {
      for await (const { event, data } of postSSE('/api/spike/stream', { message })) {
        if (event === 'token') setReply((prev) => prev + (data as { text: string }).text)
        else if (event === 'done') {
          setTiming(data as DoneData)
          setStatus('done')
        } else if (event === 'error') {
          setError((data as ErrorData).message)
          setStatus('error')
        }
      }
    } catch (err) {
      setError(err instanceof HttpError && err.status === 422 ? 'Type a message (up to 1000 characters).' : 'Could not reach the tutor.')
      setStatus('error')
    }
  }

  return (
    <main style={{ maxWidth: 640, margin: '3rem auto', padding: '0 1rem' }}>
      <h1>Socratic Tutor: streaming spike</h1>
      <textarea
        value={message}
        onChange={(e) => setMessage(e.target.value)}
        rows={3}
        style={{ width: '100%', fontSize: '1rem' }}
      />
      <button onClick={send} disabled={status === 'streaming'} style={{ marginTop: '0.5rem' }}>
        {status === 'streaming' ? 'Streaming…' : 'Send'}
      </button>
      <p style={{ whiteSpace: 'pre-wrap', minHeight: '3rem' }}>{reply}</p>
      {timing && (
        <p>
          <small>
            First word after {timing.first_token_ms} ms · full reply in {timing.total_ms} ms · stop: {timing.stop_reason}
          </small>
        </p>
      )}
      {error && <p role="alert">{error}</p>}
    </main>
  )
}
