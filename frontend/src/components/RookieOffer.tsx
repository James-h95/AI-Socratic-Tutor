import { useEffect, useState } from 'react'
import { getRookie, type RookieData } from '../lib/api'
import { navigate } from '../lib/router'
import { StarRating } from './Stars'

export function RookieButton({ sessionId, stars }: { sessionId: string; stars: number }) {
  return (
    <button className="btn" onClick={() => navigate(`/session/${sessionId}/rookie`)}>
      {stars < 3 ? 'Teach the Rookie' : 'See your stars'}
    </button>
  )
}

// On the completion card: the star rating, and the optional Rookie challenge for stars 2 and 3.
export default function RookieOffer({ sessionId }: { sessionId: string }) {
  const [data, setData] = useState<RookieData | null>(null)

  useEffect(() => {
    getRookie(sessionId)
      .then(setData)
      .catch(() => setData(null)) // optional extra: if it can't load, the card still works
  }, [sessionId])

  if (!data?.available) return null
  const count = data.stars.count
  return (
    <div className="rookie-offer">
      <StarRating count={count} />
      <p>
        {count < 3
          ? `Teach a classmate who's got something mixed up to earn ${count === 1 ? 'two more stars' : 'your last star'}. Try it now or come back later from Your sessions.`
          : 'All three stars. You understood it, taught it and used it!'}
      </p>
      <RookieButton sessionId={sessionId} stars={count} />
    </div>
  )
}
