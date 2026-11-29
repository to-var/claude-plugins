import type { Graph, Spender, Usage } from '../types'

export function compact(tokens: number): string {
  if (tokens >= 1_000_000) return `${(tokens / 1_000_000).toFixed(1)}M`
  if (tokens >= 1000) return `${(tokens / 1000).toFixed(1)}k`
  return String(tokens)
}

export function until(resetsAt: string, now: number): string {
  const minutes = Math.round((Date.parse(resetsAt) - now) / 60_000)
  if (!(minutes > 0)) return 'now'
  const days = Math.floor(minutes / 1440)
  const hours = Math.floor((minutes % 1440) / 60)
  if (days) return `${days}d ${hours}h`
  if (hours) return `${hours}h ${minutes % 60}m`
  return `${minutes}m`
}

export function graphOf(statusJson: string, fileCount: number | undefined): Graph {
  try {
    const status = JSON.parse(statusJson)
    if (!status.initialized || typeof status.fileCount !== 'number') return { state: 'uninitialized' }
    const { added = 0, modified = 0, removed = 0 } = status.pendingChanges ?? {}
    return {
      state: 'ok',
      indexed: status.fileCount,
      ...(fileCount === undefined ? {} : { notIndexed: Math.max(0, fileCount - status.fileCount) }),
      changed: added + modified + removed,
    }
  } catch {
    return { state: 'uninitialized' }
  }
}

export function graphLine(graph: Graph): string {
  if (graph.state === 'missing') return 'not installed'
  if (graph.state !== 'ok') return 'not set up'
  const missing = graph.notIndexed === undefined ? '' : ` | ${graph.notIndexed} not indexed`
  const changed = graph.changed ? `${graph.changed} changed` : 'up to date'
  return `${graph.indexed} indexed${missing} | ${changed}`
}

export function countFiles(nulList: string): number {
  return nulList.split('\0').filter(Boolean).length
}

export function countTokens(u: { input_tokens: number; output_tokens: number; cache_creation_input_tokens?: number }): number {
  return u.input_tokens + u.output_tokens + (u.cache_creation_input_tokens ?? 0)
}

function entry(s: Spender): string {
  const count = s.tokens ? ` ${compact(s.tokens)}` : ''
  return `${s.label}${count}${s.running ? ' (running)' : ''}`
}

export function tokenLine(spenders: Spender[], columns: number): string {
  if (!spenders.length) return '-'
  const entries = [...spenders].sort((a, b) => b.tokens - a.tokens).map(entry)
  // The most entries that fit with their "+N more". One is always shown; the row is cut at its edge.
  for (let shown = entries.length; ; shown--) {
    const rest = entries.length - shown
    const line = [...entries.slice(0, shown), ...(rest ? [`+${rest} more`] : [])].join(' | ')
    if (line.length <= columns || shown <= 1) return line
  }
}

const WINDOWS: Record<string, number> = { five_hour: 5 * 3_600_000, seven_day: 7 * 86_400_000 }
const LABELS: Record<string, string> = { five_hour: 'Usage', seven_day: 'Weekly Usage' }

export type Figure = { label: string; value: string; note: string }

// A figure that needs attention ends in "!".
const shown = (percent: number | undefined, isHot: boolean) =>
  percent === undefined ? '-' : `${Math.round(percent)}%${isHot ? ' !' : ''}`

// One figure per group. A limit is marked when its use is past the share of its
// window's time, the context at 80%.
export function figuresOf(usage: Usage, now: number): Figure[] {
  const context = usage.percent
  const figures: Figure[] = [
    { label: 'Context', value: shown(context, (context ?? 0) >= 80), note: '' },
  ]
  for (const [kind, label] of Object.entries(LABELS)) {
    const limit = usage.limits.find(l => l.kind === kind)
    if (!limit) continue
    const left = limit.resetsAt ? Date.parse(limit.resetsAt) - now : NaN
    const pace = Number.isNaN(left) ? undefined : Math.min(1, Math.max(0, 1 - left / WINDOWS[kind]!))
    figures.push({
      label,
      value: shown(limit.percentUsed, pace !== undefined && limit.percentUsed > pace * 100),
      note: limit.resetsAt ? until(limit.resetsAt, now) : '',
    })
  }
  return figures
}

// The length of the row that draws every group, one space apart. A group is its
// two brackets, and the label and the value with " | " between.
export function figuresWidth(figures: Figure[]): number {
  const widths = figures.map(f => f.label.length + f.value.length + 5 + (f.note ? f.note.length + 3 : 0))
  return widths.reduce((sum, width) => sum + width, figures.length - 1)
}
