import Home from './components/Home'
import SessionView from './components/SessionView'
import SummaryView from './components/SummaryView'
import { usePath } from './lib/router'

export default function App() {
  const path = usePath()
  const match = path.match(/^\/session\/([0-9a-f-]{36})(\/summary)?\/?$/)
  if (!match) return <Home />
  return match[2] ? <SummaryView sessionId={match[1]} /> : <SessionView sessionId={match[1]} />
}
