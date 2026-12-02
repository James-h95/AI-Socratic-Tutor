import celebrating from '../assets/pip-rookie-celebrating.png'
import wave from '../assets/pip-rookie-pink-v2.png'
import puzzled from '../assets/pip-rookie-puzzled.png'
import thinking from '../assets/pip-rookie-thinking.png'
import type { PatPose } from '../lib/patPose'

const POSES: Record<PatPose, string> = { wave, thinking, puzzled, celebrating }

// All four poses sit stacked in a fixed-size box and only the current one is shown:
// swaps are instant (no loading flash) and the box never changes size, so the chat
// and reply box don't move. Decorative: the dialogue itself carries the meaning.
export default function PatPortrait({ pose }: { pose: PatPose }) {
  return (
    <div className="pat-portrait" data-pose={pose} aria-hidden="true">
      {(Object.keys(POSES) as PatPose[]).map((name) => (
        <img key={name} src={POSES[name]} alt="" className={name === pose ? 'active' : ''} draggable={false} />
      ))}
    </div>
  )
}
