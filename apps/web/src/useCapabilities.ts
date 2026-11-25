import { useEffect, useState } from 'react'
import { observeSessionResponse, onSessionRestored } from './remoteSession'
import type { CinemaProfile, ImageEngine, ImageOutput } from './workspace/generation'

type CapabilityState =
  | { status: 'checking' }
  | { status: 'error' }
  | { status: 'available' | 'unavailable'; reason: string; generationReady: boolean; generationReason?: string; imageProfile?: ImageOutput; imageProfiles?: ImageOutput[]; imageEngines?: ImageEngine[];
      cinemaProfile?: CinemaProfile; cinemaReady?: boolean; cinemaGuideReady?: boolean }

export function useCapabilities() {
  const [state, setState] = useState<CapabilityState>({ status: 'checking' })
  const [attempt, setAttempt] = useState(0)

  function retry() {
    setState({ status: 'checking' })
    setAttempt((value) => value + 1)
  }

  function markUnavailable(reason: string) {
    setState((current) => 'generationReady' in current
      ? { ...current, status: 'unavailable', reason } : current)
  }

  useEffect(() => {
    const controller = new AbortController()
    const deadline = window.setTimeout(() => controller.abort(), 18000)
    let active = true

    async function check() {
      try {
        const response = await fetch('/v1/capabilities', { signal: controller.signal, cache: 'no-store' })
        const data = await response.json()
        if (!response.ok) {
          observeSessionResponse(response.status, data)
          throw new Error('API indisponível')
        }
        if (data?.schemaVersion !== '1.0'
          || !['available', 'unavailable'].includes(data.assistant?.status)
          || typeof data.assistant?.reason !== 'string'
          || !['available', 'unavailable'].includes(data.generation?.status)) {
          throw new Error('Contrato de capacidades incompatível')
        }
        if (active) setState({
          status: data.assistant.status,
          reason: data.assistant.reason,
          generationReady: data.generation.status === 'available',
          generationReason: data.generation.reason,
          imageProfile: data.generation.profile,
          imageProfiles: data.generation.profiles ?? (data.generation.profile ? [data.generation.profile] : []),
          imageEngines: data.generation.imageEngines,
          cinemaProfile: data.cinemaGeneration?.configured ? data.cinemaGeneration.profile : undefined,
          cinemaReady: data.cinemaGeneration?.status === 'available',
          cinemaGuideReady: data.cinemaGeneration?.guideReady === true,
        })
      } catch {
        if (active) setState({ status: 'error' })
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

  useEffect(() => onSessionRestored(() => setAttempt((value) => value + 1)), [])

  return { state, retry, markUnavailable }
}
