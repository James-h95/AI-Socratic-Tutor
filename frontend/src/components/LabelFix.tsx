import { useState } from 'react'
import type { Labels, RookieActivity } from '../lib/api'

type Props = {
  activity: RookieActivity
  labels: Labels
  onChange: (labels: Labels) => void
  locked: boolean // while Pat is replying, or once the challenge is done
}

/**
 * Teach the Rookie's "Use it" activity (D26): Pat has put some labels in the wrong places.
 * Tap a label, then tap another to swap them. Every label is a real button, so Tab +
 * Enter/Space work the same way. Fixing the labels alone earns nothing: the student
 * still explains why in the reply box, and the server checks both.
 */
export default function LabelFix({ activity, labels, onChange, locked }: Props) {
  const [picked, setPicked] = useState<string | null>(null)
  const [announcement, setAnnouncement] = useState('')
  const slotName = (id: string) => activity.slots.find((s) => s.id === id)?.name.toLowerCase() ?? id

  function tap(id: string) {
    if (locked) return
    if (picked === null) {
      setPicked(id)
      setAnnouncement(`${labels[id]} picked. Now choose the label to swap it with.`)
      return
    }
    if (picked !== id) {
      onChange({ ...labels, [picked]: labels[id], [id]: labels[picked] })
      setAnnouncement(`Swapped. ${labels[picked]} is now on ${slotName(id)}, and ${labels[id]} is on ${slotName(picked)}.`)
    } else {
      setAnnouncement('')
    }
    setPicked(null)
  }

  return (
    <div className="label-fix">
      {activity.diagram === 'plant-cell' && <PlantCell picked={picked} order={activity.slots.map((s) => s.id)} />}
      <div className="label-fix-slots">
        <p className="label-fix-hint">
          {locked ? 'Your labels' : 'Tap a label, then tap another to swap them. Then tell Pat why below.'}
        </p>
        <ol>
          {activity.slots.map((slot, i) => (
            <li key={slot.id}>
              <span className="label-fix-slot">
                <span className="label-fix-number" aria-hidden="true">
                  {i + 1}
                </span>
                {slot.name}
              </span>
              <button
                type="button"
                className="label-chip"
                aria-pressed={picked === slot.id}
                aria-label={`${slot.name}: ${labels[slot.id]}`}
                disabled={locked}
                onClick={() => tap(slot.id)}
              >
                {labels[slot.id]}
              </button>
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
