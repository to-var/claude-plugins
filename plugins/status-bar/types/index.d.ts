export type Limit = { kind: string; percentUsed: number; resetsAt?: string }
export type Usage = { percent?: number; limits: Limit[] }
export type Graph =
  | { state: 'ok'; indexed: number; notIndexed?: number; changed: number }
  | { state: 'missing' | 'uninitialized' }
export type Spender = { id: string; label: string; tokens: number; running: boolean }

declare module 'claude-code' {
  interface PluginState {
    'status-bar': { usage: Usage | null; graph: Graph | null; spenders: Spender[]; theme: string }
  }
}
