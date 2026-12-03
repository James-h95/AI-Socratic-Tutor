import type { ChatActivityData } from '../lib/api'

type Props = {
  activity: ChatActivityData
  open: boolean
  picked: string | null // feature id the student tapped
  onOpenChange: (open: boolean) => void
  onPick: (featureId: string) => void
  recommended: boolean // sits under the tutor message that suggested it, rather than as a shortcut
}

/**
 * Something the tutor and student look at together, inside the chat (D27). Collapsed it's one
 * button; it opens only when tapped. The student taps what they notice, then writes about it in
 * the usual reply box, and the tap is sent along with their words so the tutor can follow up.
 * The reply box and its draft are never touched, and there's no timer.
 */
export default function ChatActivity({ activity, open, picked, onOpenChange, onPick, recommended }: Props) {
  const pickedLabel = activity.features.find((f) => f.id === picked)?.label

  if (!open) {
    return (
      <div className={`chat-activity-entry ${recommended ? 'recommended' : 'shortcut'}`}>
        <button type="button" className={recommended ? 'btn secondary chat-activity-open' : 'link chat-activity-open'} onClick={() => onOpenChange(true)}>
          {activity.label}
        </button>
        {pickedLabel && <span className="chat-activity-note">You noticed {pickedLabel}</span>}
      </div>
    )
  }

  return (
    <section className="card chat-activity" aria-label={activity.label}>
      <div className="chat-activity-head">
        <h2>{activity.label}</h2>
        <button type="button" className="link" onClick={() => onOpenChange(false)}>
          Close
        </button>
      </div>
      <ActivityIllustration view={activity.view} picked={picked} />
      <p>{activity.look_for}</p>
      <div className="chat-activity-features" role="group" aria-label="What you noticed">
        {activity.features.map((feature) => (
          <button
            key={feature.id}
            type="button"
            className="label-chip"
            aria-pressed={picked === feature.id}
            onClick={() => onPick(feature.id)}
          >
            {feature.label}
          </button>
        ))}
      </div>
      <p className="chat-activity-note" aria-live="polite">
        {pickedLabel
          ? `You picked ${pickedLabel}. Now tell your tutor what you noticed, in your own words.`
          : 'Then tell your tutor what you noticed in the box below.'}
      </p>
    </section>
  )
}

export function ActivityReview({ activity, observation }: { activity: ChatActivityData; observation: string }) {
  const picked = activity.features.find((feature) => feature.label === observation)?.id ?? null
  return (
    <details className="activity-review">
      <summary>{activity.review_label || activity.label}</summary>
      <ActivityIllustration view={activity.view} picked={picked} />
    </details>
  )
}

function ActivityIllustration({ view, picked }: { view: ChatActivityData['view']; picked: string | null }) {
  if (view === 'onion-cells') return <OnionCells picked={picked} />
  if (view !== 'cell-comparison') return null
  return (
    <div className="cell-comparison" data-picked={picked ?? ''}>
      <figure>
        <figcaption>Onion skin</figcaption>
        <OnionCells picked={picked} />
      </figure>
      <figure>
        <figcaption>Human cheek</figcaption>
        <CheekCells />
      </figure>
    </div>
  )
}

// A thin slice of onion skin under a microscope: brick-like cells with thin walls and a
// dark dot (nucleus) in each. Drawn here, so there's no image to load. Tapping a feature
// highlights it in the picture.
const ROWS = [0, 1, 2]
const COLUMNS = [0, 1, 2, 3, 4]

function OnionCells({ picked }: { picked: string | null }) {
  return (
    <svg className="onion-cells" data-picked={picked ?? ''} viewBox="0 0 240 114" role="img" aria-label="Onion skin diagram. Box-like outlines are packed in rows, with dark dots inside.">
      {ROWS.map((row) =>
        COLUMNS.map((col) => {
          const x = (row % 2 ? -30 : 0) + col * 60
          const y = 3 + row * 36
          const target = row === 1 && col === 2 // the one box highlighted for "a little box shape"
          return (
            <g key={`${row}-${col}`} className={target ? 'onion-target' : undefined}>
              <rect className="onion-cell" x={x + 1} y={y} width="58" height="34" rx="5" />
              <circle className="onion-dot" cx={x + (col % 2 ? 20 : 40)} cy={y + 17} r="4.5" />
            </g>
          )
        }),
      )}
    </svg>
  )
}

function CheekCells() {
  return (
    <svg className="onion-cells" viewBox="0 0 240 114" role="img" aria-label="Human cheek sample diagram. Irregular, flattened outlines are scattered, with dark dots inside.">
      <path className="onion-cell" d="M13 38 Q14 20 35 16 L65 9 Q88 12 91 29 L81 53 Q72 62 53 58 L27 58 Q12 54 13 38Z" />
      <path className="onion-cell" d="M100 25 Q114 13 131 16 L158 22 Q174 35 157 47 L149 56 Q125 67 108 58 L100 45 Q92 34 100 25Z" />
      <path className="onion-cell" d="M24 81 Q50 75 63 65 Q78 64 89 74 L112 85 Q120 103 99 108 L73 106 Q51 113 40 103 Q24 102 24 81Z" />
      <path className="onion-cell" d="M166 74 Q161 65 176 53 L192 39 Q207 37 223 45 L233 66 Q232 81 211 90 L188 95 Q170 90 166 74Z" />
      <circle className="onion-dot" cx="52" cy="34" r="5" />
      <circle className="onion-dot" cx="132" cy="40" r="5" />
      <circle className="onion-dot" cx="71" cy="89" r="5" />
      <circle className="onion-dot" cx="200" cy="65" r="5" />
    </svg>
  )
}
