import { prepareDrafts } from './drafts'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '../../../design/tokens.css'
import './index.css'
import { App } from './App'
import './studio.css'
import './components/start.css'

const container = document.getElementById('root')
if (!container) {
  throw new Error('Elemento #root não encontrado')
}

prepareDrafts().then(() => createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>,
)).catch(() => {
  container.textContent = 'Não foi possível verificar o acesso aos seus rascunhos. '
  const retry = document.createElement('a')
  retry.href = location.href
  retry.textContent = 'Tentar novamente'
  container.append(retry)
})
