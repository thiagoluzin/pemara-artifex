import { useState, useSyncExternalStore } from 'react'
import { sessionExpired, subscribeSession, verifySession } from '../remoteSession'

export function RemoteSessionNotice() {
  const expired = useSyncExternalStore(subscribeSession, sessionExpired)
  const [checking, setChecking] = useState(false)
  const [message, setMessage] = useState('')

  if (!expired) return null

  async function verify() {
    setChecking(true)
    setMessage('')
    try {
      if (!await verifySession()) setMessage('Acesso ainda indisponível. Entre no Maestro e tente de novo.')
    } catch {
      setMessage('Falha de conexão ao conferir o acesso. Tente novamente.')
    } finally {
      setChecking(false)
    }
  }

  return <section className="remote-session" aria-label="Sessão do Maestro">
    <p role="alert">Sessão do Maestro expirada. Mantenha esta aba aberta para preservar seu rascunho.</p>
    <a className="workspace-button" href="/login" target="_blank" rel="noopener">Entrar em nova aba</a>
    <button className="workspace-button" type="button" disabled={checking} onClick={() => void verify()}>
      {checking ? 'Verificando acesso…' : 'Verificar acesso'}
    </button>
    {message && <p role="status">{message}</p>}
  </section>
}
