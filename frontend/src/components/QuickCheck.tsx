import { useState } from 'react'
import type { QuickCheckData } from '../lib/api'

const KNOWN_VIEWS = new Set(['smooth', 'pattern']) // pictures the CSS can draw; other hints are ignored

type Props = {
  check: QuickCheckData
  suggested: boolean // the student is stuck: start open
  onExplain: (label: string) => void // put "I picked … because" in the reply box
}

// An optional tap-to-choose exercise for the current goal. Tapping is the easy part;
// "Explain my choice" sends the student to say why, which the assessor then judges.
export default function QuickCheck({ check, suggested, onExplain }: Props) {
  const [open, setOpen] = useState(suggested)
  const [choiceIndex, setChoiceIndex] = useState<number | null>(null)
  const choice = choiceIndex === null ? null : check.choices[choiceIndex]

  return (
    <details className="card quick-check" open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>{suggested ? "Stuck? Here's a quick check that might help" : 'Stuck? Try a quick check'}</summary>
      <fieldset>
        <legend>{check.question}</legend>
        <div className="quick-check-choices">
          {check.choices.map((option, index) => (
            <button
              key={option.label}
              type="button"
              className="btn secondary quick-check-choice"
              aria-pressed={choiceIndex === index}
              onClick={() => setChoiceIndex(index)}
            >
              {option.view && KNOWN_VIEWS.has(option.view) && (
                <span className={`quick-check-view quick-check-view-${option.view}`} aria-hidden="true" />
              )}
              {option.label}
            </button>
          ))}
        </div>
      </fieldset>
      <div aria-live="polite">
        {choice && (
          <>
            <p>{choice.follow_up}</p>
            <button type="button" className="btn" onClick={() => onExplain(choice.label)}>
              Explain my choice
            </button>
            <p className="quick-check-note">Tell your tutor why you picked it. Your reason is what counts.</p>
          </>
        )}
      </div>
    </details>
  )
}
