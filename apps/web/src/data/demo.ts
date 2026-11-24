import type { DemoProject, ModuleInfo } from '../types'

// Dados de interface EXPLICITAMENTE DEMO — não são mídia real nem projetos salvos.
export const MODULES: ModuleInfo[] = [
  {
    id: 'cinema',
    label: 'Cinema',
    description: 'Vídeos, cenas e sequências',
  },
  {
    id: 'imago',
    label: 'Imago',
    description: 'Imagens e referências visuais',
  },
  {
    id: 'sonus',
    label: 'Sonus',
    description: 'Músicas, vozes e efeitos sonoros',
  },
]

export const DEMO_PROJECTS: DemoProject[] = [
  {
    id: 'demo-atlas', name: 'Atlas Boreal', kind: 'Série', scenes: 12, updatedAt: '2026-11-20', isDemo: true,
    description: 'Uma cartógrafa procura a origem de um mapa que só aparece durante a aurora.',
  },
  {
    id: 'demo-frequencia', name: 'Frequência da Cidade', kind: 'Clipe', scenes: 4, updatedAt: '2026-11-18', isDemo: true,
    description: 'Uma noite na cidade contada pelo som das ruas, das pontes e do último trem.',
  },
  {
    id: 'demo-jardim', name: 'Jardim de Pedra', kind: 'Trailer', scenes: 3, updatedAt: '2026-11-15', isDemo: true,
    description: 'Uma aprendiz cuida do jardim de um farol que voltou a acender sozinho.',
  },
]
