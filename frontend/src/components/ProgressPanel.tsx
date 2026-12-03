import { useState } from 'react'
import type { OutcomeStatus } from '../lib/api'
import { navigate } from '../lib/router'

const LEVEL_LABEL = { not_yet: 'Not yet', partly: 'Getting there', secure: 'Got it' } as const
const LEVEL_ICON = { not_yet: '', partly: '', secure: '✓' } as const // drawn as rings in CSS
const WIDE_SCREEN = '(min-width: 821px)' // matches the CSS breakpoint

type Props = {
  outcomes: OutcomeStatus[]
  focusId: string | null
  justSecured: string | null // briefly celebrate this outcome
}

// A sidebar on wide screens; a collapsible "Progress: 1 of 2 secure" row on phones.
export default function ProgressPanel({ outcomes, focusId, justSecured }: Props) {
  const [open, setOpen] = useState(() => window.matchMedia(WIDE_SCREEN).matches)
  const secureCount = outcomes.filter((o) => o.level === 'secure').length

  return (
    <aside className="progress card">
      <details open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
        <summary>
          <h2 className="section-title">
            Your goals <span className="count">{secureCount} of {outcomes.length} understood</span>
          </h2>
          <span className="goal-bars" aria-hidden="true">
            {outcomes.map((o) => (
              <span key={o.id} className={`goal-bar level-${o.level}`} />
            ))}
          </span>
        </summary>
        <ul>
          {outcomes.map((o) => (
            <li
              key={o.id}
              className={`outcome level-${o.level} ${o.id === focusId ? 'focus' : ''} ${o.id === justSecured ? 'just-secured' : ''}`}
            >
              <span className="level-ring" aria-hidden="true">
                {LEVEL_ICON[o.level]}
              </span>
              <span className="outcome-body">
                <span className="outcome-text">{o.text}</span>
                <span className="level-label">
                  {LEVEL_LABEL[o.level]}
                  {o.id === focusId && ' · working on now'}
                </span>
                {o.level === 'secure' && o.evidence && <span className="evidence">You said: “{o.evidence}”</span>}
              </span>
            </li>
          ))}
        </ul>
      </details>
      <button className="link" onClick={() => navigate('/')}>
        ← All topics
      </button>
    </aside>
  )
}
