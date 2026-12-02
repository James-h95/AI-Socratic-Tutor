import { useRef, type ClipboardEvent, type FormEvent, type KeyboardEvent, type Ref } from 'react'

const MAX_LENGTH = 1000 // matches the backend limit
const SHOW_COUNTER_FROM = 800
// A paste this long is probably copied from somewhere (a website, notes), not the student's own words.
const LARGE_PASTE = 60

type Props = {
  disabled: boolean
  onSend: (text: string, pasted: boolean) => void // pasted: a large paste is still in the message (D24)
  text: string
  onTextChange: (text: string) => void
  inputRef?: Ref<HTMLTextAreaElement>
}

export default function Composer({ disabled, onSend, text, onTextChange, inputRef }: Props) {
  const pastes = useRef<string[]>([]) // large chunks pasted into this message so far
  const trimmed = text.trim()
  const unfinished = /\bbecause$/i.test(trimmed) // the reason is the point of "Explain my choice"
  const canSend = !disabled && trimmed.length > 0 && !unfinished && text.length <= MAX_LENGTH

  function submit(e?: FormEvent) {
    e?.preventDefault()
    if (!canSend) return
    // Flag the message only if a large paste is still in it (pasting then deleting it doesn't count).
    const pasted = pastes.current.some((chunk) => trimmed.includes(chunk.slice(0, 40)))
    pastes.current = []
    onTextChange('')
    onSend(trimmed, pasted)
  }

  function onPaste(e: ClipboardEvent<HTMLTextAreaElement>) {
    const chunk = e.clipboardData.getData('text').trim()
    if (chunk.length >= LARGE_PASTE) pastes.current.push(chunk)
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
        onPaste={onPaste}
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
