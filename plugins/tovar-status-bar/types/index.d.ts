export type Limit = { kind: string; percentUsed: number; resetsAt?: string }
export type Usage = { percent?: number; limits: Limit[] }
export type Graph =
  | { state: 'ok'; indexed: number; notIndexed?: number; changed: number }
  | { state: 'missing' | 'uninitialized' }
export type Spender = { id: string; label: string; tokens: number; running: boolean }

export type Project = {
  folder: string
  // Absent outside a git repository.
  branch?: string
  dirty: boolean
  ahead?: number
  behind?: number
  added: number
  removed: number
  python?: string
  venv?: string
  node?: string
}

// The open pull request of a branch.
export type Pull = { branch: string; number: number; review: string }
// Input tokens of the main conversation: read from cache, and in all.
export type Cache = { read: number; total: number }

declare module 'claude-code' {
  interface PluginState {
    'tovar-status-bar': { usage: Usage | null; graph: Graph | null; spenders: Spender[]; project: Project | null; pull: Pull | null; cache: Cache }
  }
}
