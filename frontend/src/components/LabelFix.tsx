import { useState, type ReactNode } from 'react'
import type { Labels, RookieActivity } from '../lib/api'

type Props = {
  activity: RookieActivity
  labels: Labels
  onChange: (labels: Labels) => void
  locked: boolean // while Pat is replying, or once the challenge is done
}

const HINTS = {
  swap: 'Tap a label, then tap another to swap them. Then tell Pat why below.',
  choose: 'Tap the right group for each one. Then tell Pat why below.',
}

/**
 * Teach the Rookie's "Use it" activity (D26): Pat has put some labels in the wrong places.
 *   swap    tap a label, then another, to swap them (cell parts, cells and their jobs)
 *   choose  tap one option for each item (sorting into groups)
 * Everything is a real button, so Tab + Enter/Space work the same way. Fixing the labels
 * alone earns nothing: the student still explains why in the reply box, and the server
 * checks both.
 */
export default function LabelFix({ activity, labels, onChange, locked }: Props) {
  const [picked, setPicked] = useState<string | null>(null) // swap mode: the first label tapped
  const [announcement, setAnnouncement] = useState('')
  const slotName = (id: string) => activity.slots.find((s) => s.id === id)?.name ?? id

  function tapToSwap(id: string) {
    if (locked) return
    if (picked === null) {
      setPicked(id)
      setAnnouncement(`${labels[id]} picked. Now choose the label to swap it with.`)
      return
    }
    if (picked !== id) {
      onChange({ ...labels, [picked]: labels[id], [id]: labels[picked] })
      setAnnouncement(`Swapped. ${slotName(id)}: ${labels[picked]}. ${slotName(picked)}: ${labels[id]}.`)
    } else {
      setAnnouncement('')
    }
    setPicked(null)
  }

  function choose(id: string, option: string) {
    if (locked) return
    onChange({ ...labels, [id]: option })
    setAnnouncement(`${slotName(id)}: ${option}.`)
  }

  return (
    <div className="label-fix">
      {activity.diagram === 'plant-cell' && <PlantCell picked={picked} order={activity.slots.map((s) => s.id)} />}
      <div className="label-fix-slots">
        <p className="label-fix-hint">{locked ? 'Your answer' : HINTS[activity.mode]}</p>
        <ol>
          {activity.slots.map((slot, i) => (
            <li key={slot.id} className={`mode-${activity.mode}`}>
              <span className="label-fix-slot">
                {slot.view && VIEWS[slot.view] ? (
                  <span className="label-fix-view" aria-hidden="true">
                    {VIEWS[slot.view]}
                  </span>
                ) : (
                  <span className="label-fix-number" aria-hidden="true">
                    {i + 1}
                  </span>
                )}
                {slot.name}
              </span>
              {activity.mode === 'choose' ? (
                <span className="label-fix-options" role="group" aria-label={slot.name}>
                  {activity.options.map((option) => (
                    <button
                      key={option}
                      type="button"
                      className="label-chip"
                      aria-pressed={labels[slot.id] === option}
                      disabled={locked}
                      onClick={() => choose(slot.id, option)}
                    >
                      {option}
                    </button>
                  ))}
                </span>
              ) : (
                <button
                  type="button"
                  className="label-chip"
                  aria-pressed={picked === slot.id}
                  aria-label={`${slot.name}: ${labels[slot.id]}`}
                  disabled={locked}
                  onClick={() => tapToSwap(slot.id)}
                >
                  {labels[slot.id]}
                </button>
              )}
            </li>
          ))}
        </ol>
      </div>
      <p className="sr-only" aria-live="polite">
        {announcement}
      </p>
    </div>
  )
}

// A simple onion (plant) cell, drawn here so there's no image to load. Numbered markers
// point at each part; the matching label buttons sit beside it.
const MARKERS: Record<string, { x: number; y: number; to: [number, number] }> = {
  outer: { x: 222, y: 26, to: [192, 26] },
  inner: { x: 222, y: 80, to: [178, 80] },
  centre: { x: 222, y: 134, to: [134, 96] },
}

function PlantCell({ picked, order }: { picked: string | null; order: string[] }) {
  return (
    <svg className="plant-cell" viewBox="0 0 240 160" role="img" aria-label="Diagram of an onion cell with three numbered parts">
      <rect className="cell-wall" x="10" y="10" width="182" height="140" rx="18" />
      <rect className="cell-membrane" x="24" y="24" width="154" height="112" rx="12" />
      <circle className="cell-nucleus" cx="118" cy="80" r="22" />
      {order.map((id, i) => {
        const m = MARKERS[id]
        if (!m) return null
        return (
          <g key={id} className={`cell-marker ${picked === id ? 'picked' : ''}`}>
            <line x1={m.x} y1={m.y} x2={m.to[0]} y2={m.to[1]} />
            <circle cx={m.x} cy={m.y} r="11" />
            <text x={m.x} y={m.y} dy="0.35em" textAnchor="middle">
              {i + 1}
            </text>
          </g>
        )
      })}
    </svg>
  )
}

// Small pictures beside an item's name. Decorative (the name says what it is), and simple
// enough to draw inline. Unknown views are skipped, so any topic file still works.
const VIEWS: Record<string, ReactNode> = {
  yeast: (
    <svg viewBox="0 0 48 48">
      <ellipse className="pic-cell" cx="22" cy="26" rx="15" ry="12" />
      <ellipse className="pic-cell" cx="38" cy="14" rx="6" ry="5" />
      <circle className="pic-nucleus" cx="20" cy="26" r="4" />
    </svg>
  ),
  onion: (
    <svg viewBox="0 0 48 48">
      <path className="pic-plant" d="M24 8 C34 18 40 26 36 36 C33 42 15 42 12 36 C8 26 14 18 24 8 Z" />
      <path className="pic-line" d="M24 12 C30 20 32 28 30 38 M24 12 C18 20 16 28 18 38" />
      <path className="pic-line" d="M20 41 L18 46 M24 42 L24 47 M28 41 L30 46" />
    </svg>
  ),
  'red-blood-cell': (
    <svg viewBox="0 0 48 48">
      <ellipse className="pic-cell" cx="24" cy="24" rx="19" ry="17" />
      <ellipse className="pic-dimple" cx="24" cy="24" rx="9" ry="8" />
    </svg>
  ),
  'nerve-cell': (
    <svg viewBox="0 0 48 48">
      <path className="pic-line" d="M12 16 L4 8 M12 16 L3 18 M12 16 L8 26 M12 16 L18 5 M14 18 L44 40 M44 40 L47 36 M44 40 L46 46" />
      <circle className="pic-cell" cx="12" cy="16" r="6" />
      <circle className="pic-nucleus" cx="12" cy="16" r="2.5" />
    </svg>
  ),
}
