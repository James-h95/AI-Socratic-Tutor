import { useEffect, useState } from 'react'
import { getRookie, type RookieData } from '../lib/api'
import { navigate } from '../lib/router'
import { StarRating } from './Stars'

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
          ? `Want ${count === 1 ? 'the other two stars' : 'the last star'}? Teach the Rookie, a classmate who's got something mixed up. (Optional)`
          : 'All three stars. You understood it, taught it and used it!'}
      </p>
      <button className="btn" onClick={() => navigate(`/session/${sessionId}/rookie`)}>
        {count < 3 ? 'Teach the Rookie' : 'See your stars'}
      </button>
    </div>
  )
}
