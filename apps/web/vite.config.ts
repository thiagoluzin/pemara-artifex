import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

// Dev server em loopback apenas. Porta 5173 é livre (verificado no preflight).
// design/tokens.css (fonte única dos tokens) vive fora da raiz do app.
export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    fs: {
      allow: [path.resolve(__dirname, '../..')],
    },
  },
})
