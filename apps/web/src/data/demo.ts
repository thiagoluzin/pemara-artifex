import type { DemoProject, ModuleInfo } from '../types'
import atlasThumbnail from '../assets/demo/atlas-boreal.webp'
import cityThumbnail from '../assets/demo/frequencia-da-cidade.webp'
import gardenThumbnail from '../assets/demo/jardim-de-pedra.webp'

// Fixtures originais para os projetos de exemplo da Home.
export const MODULES: ModuleInfo[] = [
  {
    id: 'cinema',
    label: 'Cinema',
    description: 'Vídeos por texto, âncoras e referências',
  },
  {
    id: 'imago',
    label: 'Imago',
    description: 'Imagens, referências e identidade',
  },
  {
    id: 'sonus',
    label: 'Sonus',
    description: 'Narração, vozes e sonorização',
  },
]

export const DEMO_PROJECTS: DemoProject[] = [
  {
    id: 'demo-atlas', name: 'Atlas Boreal', kind: 'Série', scenes: 12, updatedAt: '2026-11-20', isDemo: true,
    thumbnail: atlasThumbnail,
    description: 'Uma cartógrafa procura a origem de um mapa que só aparece durante a aurora.',
  },
  {
    id: 'demo-frequencia', name: 'Frequência da Cidade', kind: 'Clipe', scenes: 4, updatedAt: '2026-11-18', isDemo: true,
    thumbnail: cityThumbnail,
    description: 'Uma noite na cidade contada pelo som das ruas, das pontes e do último trem.',
  },
  {
    id: 'demo-jardim', name: 'Jardim de Pedra', kind: 'Trailer', scenes: 3, updatedAt: '2026-11-15', isDemo: true,
    thumbnail: gardenThumbnail,
    description: 'Uma aprendiz cuida do jardim de um farol que voltou a acender sozinho.',
  },
]
