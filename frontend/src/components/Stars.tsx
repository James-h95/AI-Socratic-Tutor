import type { Stars } from '../lib/api'

// The three stars (D19): earned by understanding, never by speed, and never taken away.
const STAR_STEPS = [
  { key: 'understand', name: 'Understand it', needs: 'Show every goal in your own words' },
  { key: 'teach', name: 'Teach it', needs: "Correct the Rookie and explain why it's wrong" },
  { key: 'use', name: 'Use it', needs: "Help Pat use the idea on a new example, and say why" },
] as const

const QUOTE_WORDS = 20

function shorten(quote: string): string {
  const words = quote.split(/\s+/)
  return words.length <= QUOTE_WORDS ? quote : words.slice(0, QUOTE_WORDS).join(' ') + '…'
}

/** The three stars in a row with their names; `pop` animates the star just earned. */
export function StarTrio({ count, pop }: { count: number; pop: number | null }) {
  return (
    <ol className="star-trio" aria-label={`${count} of 3 stars`}>
      {STAR_STEPS.map((step, i) => (
        <li key={step.key} className={i < count ? 'earned' : ''}>
          <span className={`star-badge ${i === pop ? 'pop' : ''}`} aria-hidden="true">
            {i < count ? '★' : '☆'}
          </span>
          <span className="star-name">{step.name}</span>
          <span className="sr-only">{i < count ? 'earned' : 'not earned yet'}</span>
        </li>
      ))}
    </ol>
  )
}

/** "★★☆" with an accessible label. */
export function StarRating({ count }: { count: number }) {
  return (
    <span className="star-rating" aria-label={`${count} of 3 stars`}>
      {[0, 1, 2].map((i) => (
        <span key={i} aria-hidden="true" className={i < count ? 'star on' : 'star'}>
          {i < count ? '★' : '☆'}
        </span>
      ))}
    </span>
  )
}

/** Each star with what it needs, or the student's words that earned it. */
export function StarsPanel({ stars, justEarned }: { stars: Stars; justEarned: string | null }) {
  return (
    <ul className="star-steps">
      {STAR_STEPS.map((step) => {
        const star = stars[step.key]
        return (
          <li key={step.key} className={`star-step ${star.earned ? 'earned' : ''} ${justEarned === step.key ? 'just-earned' : ''}`}>
            <span className="star-icon" aria-hidden="true">
              {star.earned ? '★' : '☆'}
            </span>
            <span>
              <strong>{step.name}</strong>
              {star.earned ? (
                <>
                  {star.feedback && <span className="star-feedback">{star.feedback}</span>}
                  {star.quote && <span className="evidence">You said: “{shorten(star.quote)}”</span>}
                </>
              ) : (
                <span className="star-needs">{step.needs}</span>
              )}
            </span>
          </li>
        )
      })}
    </ul>
  )
}
