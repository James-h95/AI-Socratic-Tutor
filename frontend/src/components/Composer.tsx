import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'

const MAX_LENGTH = 1000 // matches the backend limit
const SHOW_COUNTER_FROM = 800

type Props = {
  disabled: boolean
  onSend: (text: string) => void
  initialText?: string // e.g. a message that failed to send, given back to the student
}

// To put text back after a failed send, the parent remounts this with a new `key`.
export default function Composer({ disabled, onSend, initialText = '' }: Props) {
  const [text, setText] = useState(initialText)
  const box = useRef<HTMLTextAreaElement>(null)

  // Pre-filled (e.g. "I picked … because "): focus with the cursor at the END, ready to finish it.
  useEffect(() => {
    const el = box.current
    if (!el || !initialText) return
    el.focus()
    el.setSelectionRange(el.value.length, el.value.length)
  }, [initialText])

  const trimmed = text.trim()
  const unfinished = /\bbecause$/i.test(trimmed) // the reason is the point of "Explain my choice"
  const canSend = !disabled && trimmed.length > 0 && !unfinished && text.length <= MAX_LENGTH

  function submit(e?: FormEvent) {
    e?.preventDefault()
    if (!canSend) return
    onSend(trimmed)
    setText('')
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    // Enter sends; Shift+Enter adds a new line.
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault()
      submit()
    }
  }

  return (
    <form className="composer" onSubmit={submit}>
      <label htmlFor="reply" className="sr-only">
        Your answer
      </label>
      <textarea
        id="reply"
        rows={2}
        value={text}
        maxLength={MAX_LENGTH}
        ref={box}
        placeholder={disabled ? 'Wait for the tutor…' : 'Type your answer…'}
        disabled={disabled}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={onKeyDown}
      />
      <div className="composer-row">
        <span className="counter" aria-live="polite">
          {unfinished ? 'Finish your “because…” first.' : text.length >= SHOW_COUNTER_FROM ? `${text.length} / ${MAX_LENGTH}` : ''}
        </span>
        <button className="btn" disabled={!canSend}>
          Send
        </button>
      </div>
    </form>
  )
}
