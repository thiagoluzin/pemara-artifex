export type ModuleId = 'cinema' | 'imago' | 'sonus'

export interface ModuleInfo {
  id: ModuleId
  label: string
  description: string
  cta: string
}

export interface DemoProject {
  id: string
  name: string
  kind: string
  scenes: number
  updatedAt: string
  isDemo: true
}

export interface CreatePanelState {
  module: ModuleId
  prompt: string
  durationSeconds: number
  aspectRatio: string
  qualityTier: string
  styleProfileId: string
  engineMode: 'auto' | 'specific'
}
