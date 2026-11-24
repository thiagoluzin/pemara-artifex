export type ModuleId = 'cinema' | 'imago' | 'sonus'

export interface ModuleInfo {
  id: ModuleId
  label: string
  description: string
}

export interface DemoProject {
  id: string
  name: string
  kind: string
  description: string
  thumbnail: string
  scenes: number
  updatedAt: string
  isDemo: true
}
