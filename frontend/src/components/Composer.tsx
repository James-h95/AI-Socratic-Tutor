import { useState, type FormEvent, type KeyboardEvent } from 'react'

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

  const trimmed = text.trim()
  const canSend = !disabled && trimmed.length > 0 && text.length <= MAX_LENGTH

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
        placeholder={disabled ? 'Wait for the tutor…' : 'Type your answer…'}
        disabled={disabled}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={onKeyDown}
      />
      <div className="composer-row">
        <span className="counter" aria-live="polite">
          {text.length >= SHOW_COUNTER_FROM ? `${text.length} / ${MAX_LENGTH}` : ''}
        </span>
        <button className="btn" disabled={!canSend}>
          Send
        </button>
      </div>
    </form>
  )
}
