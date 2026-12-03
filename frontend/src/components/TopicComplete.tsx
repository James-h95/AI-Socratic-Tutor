import { useEffect, useRef, useState } from 'react'
import patWave from '../assets/pip-rookie-pink-v2.png'
import { getRookie, type RookieData, type SessionData } from '../lib/api'
import { playChime, setSoundOn, soundOn } from '../lib/chime'
import { navigate } from '../lib/router'
import { StarTrio } from './Stars'

const BUBBLES = [8, 22, 38, 55, 70, 86] // left positions (%) of the rising bubbles

// Shown once every goal is secure: a celebration, what the student showed, and the
// optional Rookie challenge for stars 2 and 3. Uses the same Rookie call as before.
// `celebrate` is true only when the student's own reply just completed the topic (live),
// never on a reload or a later visit: then a modal with a chime marks the moment first.
export default function TopicComplete({ session, celebrate = false }: { session: SessionData; celebrate?: boolean }) {
  const [rookie, setRookie] = useState<RookieData | null>(null)
  const [modalOpen, setModalOpen] = useState(celebrate)
  const teachPat = () => navigate(`/session/${session.id}/rookie`)

  useEffect(() => {
    getRookie(session.id)
      .then(setRookie)
      .catch(() => setRookie(null)) // optional extra: the celebration still shows without it
  }, [session.id])

  const stars = rookie?.stars.count ?? 1 // finishing the topic is the first star
  return (
    <div className="topic-complete">
      {modalOpen && (
        <CompletionModal
          session={session}
          stars={stars}
          rookieAvailable={!!rookie?.available}
          onTeach={teachPat}
          onClose={() => setModalOpen(false)}
        />
      )}
      <section className="card complete-hero">
        <div className="bubbles" aria-hidden="true">
          {BUBBLES.map((left, i) => (
            <span key={left} style={{ left: `${left}%`, animationDelay: `${i * 0.5}s` }} className={`bubble-dot size-${i % 3}`} />
          ))}
        </div>
        <p className="kicker">{session.subtopic_title}</p>
        <h2>Topic complete!</h2>
        <p className="complete-sub">Brilliant work, {session.student_name}. You explained every goal in your own words.</p>
        <StarTrio count={stars} pop={stars === 1 ? 0 : null} />
        {stars === 1 && (
          <p className="complete-star-line">
            You earned your first star: <strong>Understand it</strong>
          </p>
        )}
      </section>

      <section className="card complete-goals">
        <h3>What you showed you understand</h3>
        <ul>
          {session.outcomes.map((o) => (
            <li key={o.id}>
              <span className="goal-tick" aria-hidden="true">✓</span>
              <span>
                <strong>{o.text}</strong>
                {o.evidence && <span className="evidence">You said: “{o.evidence}”</span>}
              </span>
            </li>
          ))}
        </ul>
      </section>

      {rookie?.available && (
        // The whole card is clickable (that's what the hover suggests); the button inside
        // stays the real control for keyboard and screen-reader users.
        <section className="card rookie-challenge" aria-label="Optional challenge" onClick={teachPat}>
          <img src={patWave} alt="" width={112} height={112} />
          <div>
            <p className="kicker">Optional challenge</p>
            <h3>Teach the Rookie</h3>
            {stars < 3 ? (
              <>
                <p>Pat, a classmate, has something about this topic mixed up. Set Pat straight to earn <strong>Teach it</strong> and <strong>Use it</strong>.</p>
                <button className="btn" onClick={(e) => { e.stopPropagation(); teachPat() }}>
                  Teach Pat now
                </button>
                <p className="star-note">It'll wait for you under Your sessions.</p>
              </>
            ) : (
              <>
                <p>All three stars. You understood it, taught it and used it!</p>
                <button className="btn" onClick={(e) => { e.stopPropagation(); teachPat() }}>
                  See your stars
                </button>
              </>
            )}
          </div>
        </section>
      )}

      <div className="actions">
        <button className="btn secondary" onClick={() => navigate(`/session/${session.id}/summary`)}>
          See parent summary
        </button>
        <button className="btn secondary" onClick={() => navigate('/')}>
          Choose another topic
        </button>
      </div>
    </div>
  )
}

type ModalProps = {
  session: SessionData
  stars: number
  rookieAvailable: boolean
  onTeach: () => void
  onClose: () => void
}

// The moment of finishing: a native <dialog> (focus trap, Esc to close and screen-reader
// semantics come built in), a star pop and a soft chime that students can mute.
function CompletionModal({ session, stars, rookieAvailable, onTeach, onClose }: ModalProps) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [sound, setSound] = useState(soundOn)

  useEffect(() => {
    dialog.current?.showModal()
    playChime()
  }, [])

  // "Keep looking" and Esc both close the native dialog; listen for its own close event
  // so the modal is removed either way (React's onClose prop didn't fire for <dialog>).
  useEffect(() => {
    const el = dialog.current
    el?.addEventListener('close', onClose)
    return () => el?.removeEventListener('close', onClose)
  }, [onClose])

  function toggleSound() {
    setSoundOn(!sound)
    setSound(!sound)
  }

  return (
    <dialog ref={dialog} className="complete-modal" aria-labelledby="complete-modal-title">
      <button className="sound-toggle" onClick={toggleSound} aria-pressed={sound} aria-label="Sound" title={sound ? 'Sound on' : 'Sound off'}>
        {sound ? '🔊' : '🔇'}
      </button>
      <p className="kicker">{session.subtopic_title}</p>
      <h2 id="complete-modal-title">Topic complete!</h2>
      <p className="complete-sub">Brilliant work, {session.student_name}. You explained every goal in your own words.</p>
      <StarTrio count={stars} pop={stars === 1 ? 0 : null} />
      <p className="complete-star-line">
        You earned your first star: <strong>Understand it</strong>
      </p>
      <div className="actions">
        {rookieAvailable && (
          <button className="btn" onClick={onTeach} autoFocus>
            Teach Pat now
          </button>
        )}
        <button className="btn secondary" onClick={() => dialog.current?.close()} autoFocus={!rookieAvailable}>
          Keep looking
        </button>
      </div>
    </dialog>
  )
}
