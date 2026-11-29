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

const NAMES: Record<string, string> = { five_hour: 'Usage', seven_day: 'Weekly' }

export function usageLine(usage: Usage, now: number): string {
  const parts = [`Context ${usage.percent === undefined ? '-' : `${Math.round(usage.percent)}%`}`]
  for (const kind of Object.keys(NAMES)) {
    const limit = usage.limits.find(l => l.kind === kind)
    if (!limit) continue
    const reset = limit.resetsAt ? ` (resets in ${until(limit.resetsAt, now)})` : ''
    parts.push(`${NAMES[kind]} ${Math.round(limit.percentUsed)}%${reset}`)
  }
  return parts.join(' | ')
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
  if (graph.state === 'missing') return 'codegraph: not installed'
  if (graph.state !== 'ok') return 'codegraph: not set up'
  const missing = graph.notIndexed === undefined ? '' : ` | ${graph.notIndexed} not indexed`
  const changed = graph.changed ? `${graph.changed} changed` : 'up to date'
  return `codegraph: ${graph.indexed} indexed${missing} | ${changed}`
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
  if (!spenders.length) return 'tokens: -'
  const entries = [...spenders].sort((a, b) => b.tokens - a.tokens).map(entry)
  // The most entries that fit with their "+N more". One is always shown; the row is cut at its edge.
  for (let shown = entries.length; ; shown--) {
    const rest = entries.length - shown
    const line = `tokens: ${[...entries.slice(0, shown), ...(rest ? [`+${rest} more`] : [])].join(' | ')}`
    if (line.length <= columns || shown <= 1) return line
  }
}
