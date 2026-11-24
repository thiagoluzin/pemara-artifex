import { useEffect, useState } from 'react'

type CapabilityState = 'checking' | 'unavailable' | 'error'

export function useCapabilities() {
  const [status, setStatus] = useState<CapabilityState>('checking')
  const [attempt, setAttempt] = useState(0)

  function retry() {
    setStatus('checking')
    setAttempt((value) => value + 1)
  }

  useEffect(() => {
    const controller = new AbortController()
    const deadline = window.setTimeout(() => controller.abort(), 5000)
    let active = true

    async function check() {
      try {
        const response = await fetch('/v1/capabilities', { signal: controller.signal, cache: 'no-store' })
        if (!response.ok) throw new Error('API indisponível')
        const data = await response.json()
        if (data?.schemaVersion !== '1.0' || data.assistant?.status !== 'unavailable'
          || data.generation?.status !== 'unavailable') {
          throw new Error('Contrato de capacidades incompatível')
        }
        if (active) setStatus('unavailable')
      } catch {
        if (active) setStatus('error')
      } finally {
        window.clearTimeout(deadline)
      }
    }

    void check()
    return () => {
      active = false
      window.clearTimeout(deadline)
      controller.abort()
    }
  }, [attempt])

  return { status, retry }
}
