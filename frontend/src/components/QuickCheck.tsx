import { useState } from 'react'
import type { QuickCheckData } from '../lib/api'

export default function QuickCheck({ check }: { check: QuickCheckData }) {
  const [choiceIndex, setChoiceIndex] = useState<number | null>(null)
  const choice = choiceIndex === null ? null : check.choices[choiceIndex]

  return (
    <details className="card quick-check">
      <summary>Try a quick check</summary>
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
              <span className={`quick-check-view quick-check-view-${option.view}`} aria-hidden="true" />
              {option.label}
            </button>
          ))}
        </div>
      </fieldset>
      <div aria-live="polite">
        {choice && (
          <>
            <p>{choice.follow_up}</p>
            <p className="quick-check-note">Use what you notice to help answer your tutor below.</p>
          </>
        )}
      </div>
    </details>
  )
}
