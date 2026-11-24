import type { DemoProject, ModuleInfo } from '../types'

// Dados de interface EXPLICITAMENTE DEMO — não são mídia real nem projetos salvos.
export const MODULES: ModuleInfo[] = [
  {
    id: 'cinema',
    label: 'Cinema',
    description: 'Vídeos, cenas e filmes completos',
    cta: 'Criar vídeo',
  },
  {
    id: 'imago',
    label: 'Imago',
    description: 'Imagens e edição profissional',
    cta: 'Criar imagem',
  },
  {
    id: 'sonus',
    label: 'Sonus',
    description: 'Músicas, vozes e efeitos sonoros',
    cta: 'Criar áudio',
  },
]

export const DEMO_PROJECTS: DemoProject[] = [
  { id: 'demo-yuyu', name: 'Yu Yu Hakusho', kind: 'Série', scenes: 12, updatedAt: '2026-11-20', isDemo: true },
  { id: 'demo-samurai', name: 'Samurai Realista', kind: 'Clipe', scenes: 4, updatedAt: '2026-11-18', isDemo: true },
  { id: 'demo-fantasia', name: 'Fantasia Épica', kind: 'Trailer', scenes: 3, updatedAt: '2026-11-15', isDemo: true },
]

export const DEMO_PROJECTS_NOTE =
  'Projetos de exemplo (DEMO) — nenhum projeto foi salvo ainda.'

export const QUALITY_TIERS = [
  { id: 'standard', label: 'Padrão' },
  { id: 'hd', label: 'HD (1080p)' },
  { id: 'uhd', label: 'UHD (4K)' },
] as const

export const ASPECT_RATIOS = [
  { id: '16:9', label: '16:9 (Cinema)' },
  { id: '9:16', label: '9:16 (Retrato)' },
  { id: '1:1', label: '1:1 (Quadrado)' },
  { id: '4:3', label: '4:3 (Clássico)' },
] as const

export const STYLE_PROFILES = [
  { id: 'realista', label: 'Realista' },
  { id: 'anime', label: 'Anime' },
  { id: 'cinematic', label: 'Cinematográfico' },
  { id: 'cartoon', label: 'Cartoon' },
] as const

export const DURATION_OPTIONS = [5, 10, 15, 30] as const
