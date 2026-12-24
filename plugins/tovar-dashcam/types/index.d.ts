export type StepState = 'waiting' | 'running' | 'done' | 'warning' | 'failed'
export type Step = { label: string; value: number; state: StepState; detail: string }
export type Output = { label: string; path: string }

// One run of scripts/dashcam.py, as scripts/dashcam/job.py writes it.
export type Job = {
  id: string
  session: string
  kind: string
  title: string
  state: 'running' | 'done' | 'failed' | 'stopped'
  startedAt: number
  updatedAt: number
  steps: Step[]
  warnings: string[]
  outputs: Output[]
  preview: string | null
  message: string
}

// The newest picture: the run it belongs to and the PNG file as base64.
export type Picture = { id: string; png: string }

declare module 'claude-code' {
  interface PluginState {
    'tovar-dashcam': { jobs: Shaped<Job[]>; picture: Shaped<Picture | null> }
  }
}
