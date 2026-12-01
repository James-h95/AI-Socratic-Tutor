import { useState } from 'react'
import type { OutcomeStatus } from '../lib/api'
import { navigate } from '../lib/router'

const LEVEL_LABEL = { not_yet: 'Not yet', partly: 'Partly', secure: 'Secure' } as const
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
            Your progress <span className="count">{secureCount} of {outcomes.length} secure</span>
          </h2>
        </summary>
        <ul>
          {outcomes.map((o) => (
            <li
              key={o.id}
              className={`outcome level-${o.level} ${o.id === focusId ? 'focus' : ''} ${o.id === justSecured ? 'just-secured' : ''}`}
            >
              <span className="pill">{LEVEL_LABEL[o.level]}</span>
              <span>{o.text}</span>
              {o.level === 'secure' && o.evidence && <span className="evidence">You said: “{o.evidence}”</span>}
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
