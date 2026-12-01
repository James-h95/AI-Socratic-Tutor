// Server-Sent Events over a fetch POST.
// EventSource can only do GET, so we read the response body stream ourselves.

export type SSEEvent = {
  event: string
  data: unknown
}

export class HttpError extends Error {
  status: number
  retryAfter: number
  constructor(status: number, message: string, retryAfter = 0) {
    super(message)
    this.status = status
    this.retryAfter = retryAfter
  }
}

/**
 * POST `body` as JSON and yield each SSE event as it arrives.
 * Throws HttpError for a non-2xx response (e.g. 422 validation errors).
 */
export async function* postSSE(url: string, body: unknown, signal?: AbortSignal): AsyncGenerator<SSEEvent> {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify(body),
    signal,
  })
  if (!res.ok || !res.body) {
    const retryAfter = Number(res.headers.get('Retry-After')) || 0
    throw new HttpError(res.status, await res.text(), retryAfter)
  }
  yield* readSSE(res.body)
}

/** Parse an SSE byte stream. Handles events split across network chunks. */
export async function* readSSE(stream: ReadableStream<Uint8Array>): AsyncGenerator<SSEEvent> {
  const reader = stream.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    // stream: true keeps multi-byte characters split across chunks intact.
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n')
    // A blank line ends an event; anything after the last one is incomplete.
    let boundary = buffer.indexOf('\n\n')
    while (boundary !== -1) {
      const parsed = parseEvent(buffer.slice(0, boundary))
      if (parsed) yield parsed
      buffer = buffer.slice(boundary + 2)
      boundary = buffer.indexOf('\n\n')
    }
  }
}

function parseEvent(block: string): SSEEvent | null {
  let event = 'message'
  const dataLines: string[] = []
  for (const line of block.split('\n')) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart())
  }
  if (dataLines.length === 0) return null
  return { event, data: JSON.parse(dataLines.join('\n')) }
}
