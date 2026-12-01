import Home from './components/Home'
import SessionView from './components/SessionView'
import { usePath } from './lib/router'

export default function App() {
  const path = usePath()
  const match = path.match(/^\/session\/([0-9a-f-]{36})\/?$/)
  return match ? <SessionView sessionId={match[1]} /> : <Home />
}
