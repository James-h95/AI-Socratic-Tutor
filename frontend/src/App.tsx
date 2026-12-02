import Home from './components/Home'
import RookieView from './components/RookieView'
import SessionView from './components/SessionView'
import SummaryView from './components/SummaryView'
import { usePath } from './lib/router'

export default function App() {
  const path = usePath()
  const match = path.match(/^\/session\/([0-9a-f-]{36})(?:\/(summary|rookie))?\/?$/)
  if (!match) return <Home />
  if (match[2] === 'summary') return <SummaryView sessionId={match[1]} />
  if (match[2] === 'rookie') return <RookieView sessionId={match[1]} />
  return <SessionView key={match[1]} sessionId={match[1]} />
}
