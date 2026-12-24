import type { Job, Step } from '../types'

// A run writes its file every 5 seconds. Silence for this long means it was killed.
export const SILENT_MS = 20_000
export const SHOWN = 3

const COMMAND = /[\\/]tovar-dashcam[\\/](?:[^"'\n]*[\\/])?scripts[\\/]dashcam\.py["']?\s+(join|compare|render|plates)\b/

export const isRun = (command: unknown) => typeof command === 'string' && COMMAND.test(command)

// A whole PNG header, in base64. A picture that is still being written would blank the pane.
export const isPng = (base64: string) => base64.startsWith('iVBORw0KGgoAAAANSUhEUg')

const list = (value: unknown) => (Array.isArray(value) ? value : [])

// The run in a status file, or null when the file is not one (or is half written).
export function parseJob(text: string): Job | null {
  try {
    const raw = JSON.parse(text)
    if (raw?.v !== 1 || typeof raw.id !== 'string' || typeof raw.startedAt !== 'number') return null
    return {
      id: raw.id, session: String(raw.session ?? ''), kind: String(raw.kind ?? ''), title: String(raw.title || 'Dashcam'),
      state: raw.state, startedAt: raw.startedAt, updatedAt: Number(raw.updatedAt) || raw.startedAt,
      steps: list(raw.steps), warnings: list(raw.warnings).map(String), outputs: list(raw.outputs),
      preview: typeof raw.preview === 'string' ? raw.preview : null, message: String(raw.message ?? ''),
    }
  } catch {
    return null
  }
}

// The newest runs of this session, newest first.
export function pickJobs(all: (Job | null)[], session: string, now: number): Job[] {
  return all
    .filter((job): job is Job => job !== null && job.session === session)
    .sort((a, b) => b.startedAt - a.startedAt)
    .slice(0, SHOWN)
    .map(job => (job.state === 'running' && now - job.updatedAt > SILENT_MS ? { ...job, state: 'stopped' as const } : job))
}

export function clock(ms: number) {
  const s = Math.max(0, Math.round(ms / 1000))
  return s >= 3600
    ? `${Math.floor(s / 3600)}:${String(Math.floor(s / 60) % 60).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
    : `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

export const overall = (steps: Step[]) =>
  steps.length === 0 ? undefined : steps.reduce((sum, step) => sum + (Number(step.value) || 0), 0) / steps.length

const HEADS = { running: 'Working', done: 'Done', failed: 'Failed', stopped: 'Stopped' } as const
export const headOf = (job: Job) => `${HEADS[job.state] ?? 'Working'} in ${clock(job.updatedAt - job.startedAt)}`.replace('Working in', 'Working,')

export const COLORS = { running: 'cyan', done: 'green', warning: 'yellow', failed: 'red', stopped: 'yellow', waiting: undefined } as const
export const MARKS = { running: '>', done: '+', warning: '!', failed: 'x', waiting: '-' } as const

// The command that shows a file in the file manager of this computer.
export function revealCommand(path: string): string[] {
  if (/^[A-Za-z]:[\\/]/.test(path)) return ['explorer.exe', `/select,${path.replace(/\//g, '\\')}`]
  return path.startsWith('/Users/') || path.startsWith('/Volumes/') ? ['open', '-R', path] : ['xdg-open', path.replace(/\/[^/]*$/, '') || '/']
}
