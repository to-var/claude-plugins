import type { Register } from 'claude-code'

import type { NamesData } from '../types'
import { parseNames } from './names-data'
import { pickName } from './party'

// Gives each sub-agent a name from the active agent names list.

let active: NamesData | null = null
let loading: Promise<void> | null = null
const used: string[] = []

async function ensureNames($: any): Promise<void> {
  loading ??= (async () => {
    try {
      const run = await $.process.run([
        'python3', `${$.plugin.root}/scripts/customize.py`, 'agent-names', 'active', '--json',
      ])
      active = run.exitCode === 0 ? parseNames(run.stdout) : null
    } catch {
      active = null
    }
    $.ui.log(
      active === null
        ? 'tovar-customize: no active agent names, sub-agents keep their names'
        : `tovar-customize: agent names from ${active.set === null ? 'custom content' : `set ${active.set}`}`,
      { to: 'debug' },
    )
  })()
  return loading
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await ensureNames($)
    used.length = 0
    return next(e)
  })

  on('tool.call', { tool: 'Agent' }, async ($, e, next) => {
    await ensureNames($)
    const name = pickName(active?.names ?? [], used)
    if (name === null) return next(e)
    used.push(name)
    return next({ ...e, description: name })
  })
}
