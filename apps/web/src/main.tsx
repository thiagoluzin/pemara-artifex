import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '../../../design/tokens.css'
import './index.css'
import { App } from './App'

const container = document.getElementById('root')
if (!container) {
  throw new Error('Elemento #root nÃ£o encontrado')
}

createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>,
)




