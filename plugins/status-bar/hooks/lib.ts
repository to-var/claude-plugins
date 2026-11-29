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

const CELLS = 12
const WINDOWS: Record<string, number> = { five_hour: 5 * 3_600_000, seven_day: 7 * 86_400_000 }
const LABELS: Record<string, string> = { five_hour: 'Usage  ', seven_day: 'Weekly ' }

export type Part = { text: string; tone: 'fill' | 'mark' | 'dim' }
export type Bar = { label: string; value: string; note: string; hot: boolean; parts: Part[] }

// The head shows the share used. The mark shows how much of the window's time passed.
export function track(percent: number | undefined, pace?: number): Part[] {
  const cell = (share: number) => Math.min(CELLS - 1, Math.max(0, Math.floor(share * CELLS)))
  const head = percent === undefined ? -1 : cell(percent / 100)
  const mark = pace === undefined ? -1 : cell(pace)
  const parts: Part[] = []
  for (let i = 0; i < CELLS; i++) {
    const [text, tone]: [string, Part['tone']] =
      i === head ? ['▶', 'fill'] : i === mark ? ['│', 'mark'] : i < head ? ['━', 'fill'] : ['╌', 'dim']
    const last = parts[parts.length - 1]
    if (last && last.tone === tone) last.text += text
    else parts.push({ text, tone })
  }
  return parts
}

const shown = (percent: number | undefined) => (percent === undefined ? '-' : `${Math.round(percent)}%`)

export function barsOf(usage: Usage, now: number): Bar[] {
  const context = usage.percent
  const bars: Bar[] = [
    { label: 'Context', value: shown(context), note: '', hot: (context ?? 0) >= 80, parts: track(context) },
  ]
  for (const [kind, label] of Object.entries(LABELS)) {
    const limit = usage.limits.find(l => l.kind === kind)
    if (!limit) continue
    const left = limit.resetsAt ? Date.parse(limit.resetsAt) - now : NaN
    const pace = Number.isNaN(left) ? undefined : Math.min(1, Math.max(0, 1 - left / WINDOWS[kind]!))
    const hot = pace !== undefined && limit.percentUsed > pace * 100
    const notes = [limit.resetsAt ? `resets in ${until(limit.resetsAt, now)}` : '', hot ? 'ahead of pace' : '']
    bars.push({
      label,
      value: shown(limit.percentUsed),
      note: notes.filter(Boolean).join('  '),
      hot,
      parts: track(limit.percentUsed, pace),
    })
  }
  return bars
}

function parsed(text: string | undefined): any {
  try {
    return JSON.parse(text ?? '')
  } catch {
    return undefined
  }
}

// The same order tmux-skins uses: the customize master first, then the files of earlier versions.
export function setName(master: string | undefined, state: string | undefined, settings: string | undefined): string | undefined {
  const legacy = () =>
    /\/tovar-themes\/([a-z0-9-]+)\//.exec(String(parsed(settings)?.spinnerTipsOverride?.tipsFile ?? ''))?.[1]
  if (master !== undefined) {
    const data = parsed(master)
    return (data?.format === 1 && data.spinner?.set) || legacy()
  }
  return parsed(state)?.theme || legacy()
}
