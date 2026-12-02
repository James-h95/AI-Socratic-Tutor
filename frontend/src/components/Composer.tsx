import { type FormEvent, type KeyboardEvent, type Ref } from 'react'

const MAX_LENGTH = 1000 // matches the backend limit
const SHOW_COUNTER_FROM = 800

type Props = {
  disabled: boolean
  onSend: (text: string) => void
  text: string
  onTextChange: (text: string) => void
  inputRef?: Ref<HTMLTextAreaElement>
}

export default function Composer({ disabled, onSend, text, onTextChange, inputRef }: Props) {
  const trimmed = text.trim()
  const unfinished = /\bbecause$/i.test(trimmed) // the reason is the point of "Explain my choice"
  const canSend = !disabled && trimmed.length > 0 && !unfinished && text.length <= MAX_LENGTH

  function submit(e?: FormEvent) {
    e?.preventDefault()
    if (!canSend) return
    onTextChange('')
    onSend(trimmed)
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
        ref={inputRef}
        placeholder={disabled ? 'Wait for the tutor…' : 'Type your answer…'}
        disabled={disabled}
        onChange={(e) => onTextChange(e.target.value)}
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
