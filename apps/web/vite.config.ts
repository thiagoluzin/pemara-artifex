import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

function localPort(name: string, fallback: number): number {
  const port = Number(process.env[name] ?? fallback)
  if (!Number.isInteger(port) || port < 1024 || port > 65535) {
    throw new Error(`${name} deve ser uma porta entre 1024 e 65535`)
  }
  return port
}

const loopback = {
  host: '127.0.0.1',
  strictPort: true,
  proxy: {
    '^/v1/(?:health|capabilities|sonus|music|quick|cinema/options|(?:codex/(?:turns|projects/[0-9a-f-]+/drafts)|projects|assets|engines|profiles|loras|generations)(?:/[^?]+)?)(?:\\?|$)': {
      target: `http://127.0.0.1:${localPort('ARTIFEX_API_PORT', 8000)}`,
      headers: { 'X-Artifex-Bridge-Token': process.env.ARTIFEX_BRIDGE_TOKEN ?? '' },
    },
  },
}

export default defineConfig({
  plugins: [react()],
  server: {
    ...loopback,
    port: localPort('ARTIFEX_WEB_PORT', 5173),
    fs: {
      allow: [__dirname, path.resolve(__dirname, '../../design')],
    },
  },
  preview: loopback,
})
