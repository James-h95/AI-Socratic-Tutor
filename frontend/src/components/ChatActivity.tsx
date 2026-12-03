import type { ReactNode } from 'react'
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
  const pickedFeature = activity.features.find((feature) => feature.id === picked)

  if (!open) {
    return (
      <div className={`chat-activity-entry ${recommended ? 'recommended' : 'shortcut'}`}>
        <button type="button" className={recommended ? 'btn secondary chat-activity-open' : 'link chat-activity-open'} onClick={() => onOpenChange(true)}>
          {activity.label}
        </button>
        {pickedFeature && <span className="chat-activity-note">You noticed {pickedFeature.label}</span>}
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
        {pickedFeature?.follow_up ?? 'Tell your tutor what you noticed in the box below.'}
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
  // Side-by-side pictures: the figure(s) the picked answer is about get a gold outline.
  // Captions only name what's shown; the student works out the rest.
  if (view === 'yeast-onion') {
    return (
      <Comparison
        picked={picked}
        figures={[
          { caption: 'Yeast', pickedBy: ['yeast-whole', 'both-whole'], picture: <YeastCell /> },
          { caption: 'Onion', pickedBy: ['onion-whole', 'both-whole'], picture: <OnionCells picked={null} /> },
        ]}
      />
    )
  }
  if (view === 'animal-cell') return <AnimalCell picked={picked} />
  if (view === 'leaf-cheek') {
    return (
      <Comparison
        picked={picked}
        figures={[
          { caption: 'Leaf cell', pickedBy: [], picture: <LeafCell picked={picked} /> },
          { caption: 'Cheek cell', pickedBy: ['cheek'], picture: <CheekCell /> },
        ]}
      />
    )
  }
  if (view === 'nerve-shapes') {
    return (
      <Comparison
        picked={picked}
        figures={[
          { caption: 'A', pickedBy: ['short', 'either'], picture: <NerveCell long={false} /> },
          { caption: 'B', pickedBy: ['long', 'either'], picture: <NerveCell long /> },
        ]}
      />
    )
  }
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

function YeastCell() {
  return (
    <svg className="onion-cells" viewBox="0 0 240 114" role="img" aria-label="Yeast diagram. One oval outline with a dark dot inside and a small bump on one side, with empty space all around it.">
      <ellipse className="onion-cell" cx="112" cy="60" rx="34" ry="26" />
      <ellipse className="onion-cell" cx="148" cy="36" rx="11" ry="9" />
      <circle className="onion-dot" cx="106" cy="62" r="6" />
    </svg>
  )
}

type Figure = { caption: string; pickedBy: string[]; picture: ReactNode }

function Comparison({ picked, figures }: { picked: string | null; figures: Figure[] }) {
  return (
    <div className="cell-comparison">
      {figures.map((figure) => (
        <figure key={figure.caption} className={picked && figure.pickedBy.includes(picked) ? 'picked' : undefined}>
          <figcaption>{figure.caption}</figcaption>
          {figure.picture}
        </figure>
      ))}
    </div>
  )
}

// LO3: a simple animal cell. The picked part is outlined in gold.
function AnimalCell({ picked }: { picked: string | null }) {
  return (
    <svg className="onion-cells part-picture" data-picked={picked ?? ''} viewBox="0 0 240 114" role="img" aria-label="Animal cell diagram. A thin outer layer, a round part in the middle, and a few small bean shapes.">
      <ellipse className="onion-cell part-membrane" cx="120" cy="57" rx="100" ry="48" />
      <circle className="onion-cell part-nucleus" cx="120" cy="57" r="17" />
      <circle className="onion-dot" cx="120" cy="57" r="5" />
      {[[62, 40, -20], [70, 78, 15], [175, 38, 25], [176, 78, -10]].map(([x, y, turn]) => (
        <g key={`${x}-${y}`} className="part-mitochondria" transform={`rotate(${turn} ${x} ${y})`}>
          <ellipse className="onion-cell" cx={x} cy={y} rx="15" ry="7" />
          <path className="mito-fold" d={`M${x - 10} ${y} q5 -5 6.5 0 t6.5 0 t6.5 0`} />
        </g>
      ))}
    </svg>
  )
}

// LO4: a boxy plant cell with a thick wall and green parts (chloroplasts, unnamed).
function LeafCell({ picked }: { picked: string | null }) {
  return (
    <svg className="onion-cells part-picture" data-picked={picked ?? ''} viewBox="0 0 240 114" role="img" aria-label="Leaf cell diagram. A boxy cell with a thick outer wall, a thin layer inside it, a round part, and small green ovals.">
      <rect className="onion-cell part-wall" x="44" y="6" width="152" height="102" rx="6" />
      <rect className="onion-cell" x="54" y="16" width="132" height="82" rx="4" />
      <circle className="onion-dot" cx="150" cy="58" r="7" />
      {[[74, 32], [100, 28], [80, 60], [104, 80], [128, 34], [74, 84], [166, 86]].map(([x, y]) => (
        <ellipse key={`${x}-${y}`} className="part-green" cx={x} cy={y} rx="9" ry="5" />
      ))}
    </svg>
  )
}

function CheekCell() {
  return (
    <svg className="onion-cells" viewBox="0 0 240 114" role="img" aria-label="Cheek cell diagram. A soft, rounded, uneven outline with a round part inside.">
      <path className="onion-cell" d="M70 30 Q95 6 135 14 Q178 18 186 50 Q192 84 158 98 Q118 112 84 98 Q52 86 54 58 Q56 40 70 30Z" />
      <circle className="onion-dot" cx="118" cy="56" r="7" />
    </svg>
  )
}

// LO5: the same nerve cell body with a short or a long extension.
function NerveCell({ long }: { long: boolean }) {
  const end = long ? 218 : 104
  return (
    <svg className="onion-cells" viewBox="0 0 240 114" role="img" aria-label={`Nerve cell diagram with ${long ? 'one very long' : 'a short'} extension.`}>
      <path className="nerve-line" d="M34 57 L14 34 M34 57 L10 60 M34 57 L18 84 M34 57 L40 26" />
      <path className="nerve-line" d={`M44 57 L${end} 57 M${end} 57 L${end + 8} 48 M${end} 57 L${end + 8} 66`} />
      <circle className="onion-cell" cx="36" cy="57" r="13" />
      <circle className="onion-dot" cx="36" cy="57" r="5" />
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
