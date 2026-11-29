import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Graph, Spender, Usage } from '../types'
import { barsOf, countFiles, countTokens, graphLine, graphOf, setName, tokenLine, usageLine } from './lib'
import { paletteOf } from './palettes'

const usage = atom({ plugin: 'status-bar', key: 'usage' } as const, null as Usage | null)
const graph = atom({ plugin: 'status-bar', key: 'graph' } as const, null as Graph | null)
const spenders = atom({ plugin: 'status-bar', key: 'spenders' } as const, [] as Spender[])
const theme = atom({ plugin: 'status-bar', key: 'theme' } as const, '')

const STATUS = ['codegraph', 'status', '--json']
const FILES = ['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z']

// A process that cannot start throws; the caller treats that like a failure.
async function run($: EngineInterface, argv: string[]) {
  try {
    return await $.process.run(argv)
  } catch {
    return null
  }
}

async function readGraph($: EngineInterface): Promise<Graph> {
  // On Windows codegraph is a .cmd file, which only a shell can start.
  const status = (await run($, STATUS)) ?? (await run($, ['cmd', '/c', ...STATUS]))
  if (!status || (status.exitCode !== 0 && !status.stdout.trim())) return { state: 'missing' }
  const files = await run($, FILES)
  const count = files && files.exitCode === 0 && !files.isStdoutTruncated ? countFiles(files.stdout) : undefined
  return graphOf(status.stdout, count)
}

async function refreshGraph($: EngineInterface) {
  const next = await readGraph($)
  await update($, graph, () => next)
}

async function readText($: EngineInterface, path: string) {
  try {
    return String(await $.fs.read(path))
  } catch {
    return undefined
  }
}

async function refreshTheme($: EngineInterface) {
  const home = (await $.env.get('USERPROFILE')) ?? (await $.env.get('HOME'))
  const config = (await $.env.get('CLAUDE_CONFIG_DIR')) ?? `${home}/.claude`
  const master = await readText($, `${config}/customize/settings.json`)
  let state: string | undefined
  try {
    const folder = (await $.fs.list(`${config}/plugins/data`)).find(f => f.name.startsWith('tovar-core'))
    if (folder) state = await readText($, `${config}/plugins/data/${folder.name}/state.json`)
  } catch {
    // No data folder: no state of an earlier version.
  }
  const name = setName(master, state, await readText($, `${config}/settings.json`))
  await update($, theme, () => name ?? '')
}

async function labelOf($: EngineInterface, id: string) {
  try {
    const agent = (await $.agent.list()).find((a: { id: string }) => a.id === id)
    return agent?.name ?? agent?.description ?? id
  } catch {
    return id
  }
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const result = await next(e)
    try {
      const now = await $.session.usage()
      await update($, usage, () => ({ percent: now.context.percent, limits: now.rateLimits }))
      await refreshTheme($)
      await refreshGraph($)
    } catch (error) {
      $.ui.log(`status-bar: ${error}`)
    }
    return result
  })

  on('session.measure', async ($, e, next) => {
    await update($, usage, () => ({ percent: e.context.percent, limits: e.rateLimits }))
    return next(e)
  })

  on('agent.spawn', async ($, e, next) => {
    const result = await next(e)
    const id = result.agentId
    if (id) {
      const added = { id, label: e.name ?? e.description, tokens: 0, running: true }
      await update($, spenders, list => [...list.filter(s => s.id !== id), added])
    }
    return result
  })

  on('turn.complete', async ($, e, next) => {
    const result = await next(e)
    const id = e.agentId ?? 'main'
    const tokens = e.usage ? countTokens(e.usage) : 0
    try {
      const label = id === 'main' ? 'main' : await labelOf($, id)
      await update($, spenders, list => {
        const old = list.find(s => s.id === id)
        if (!old && !tokens) return list
        const entry = { id, label: old?.label ?? label, tokens: (old?.tokens ?? 0) + tokens, running: false }
        return [...list.filter(s => s.id !== id), entry]
      })
      if (!e.agentId) {
        await refreshTheme($)
        await refreshGraph($)
      }
    } catch (error) {
      $.ui.log(`status-bar: ${error}`)
    }
    return result
  })

  on('classic.SessionStart', async ($, e, next) => {
    if (e.source === 'clear') await update($, spenders, () => [])
    return next(e)
  })

  on('ui.render', { component: 'StatusLine' }, async ($, e, next) => {
    const [now, codegraph, spent] = [await read($, usage), await read($, graph), await read($, spenders)]
    const { maxRows, columns } = e.props
    if (maxRows < 1 || (!now && !codegraph && !spent.length)) return next(e)

    const time = await $.clock.now()
    const figures = now ?? { limits: [] }
    const others = [...(codegraph ? [graphLine(codegraph)] : []), tokenLine(spent, columns)]
    const bars = barsOf(figures, time)
    // One row a bar when they all fit, else the figures share one row.
    const isWide = bars.length + others.length <= maxRows && columns >= 64
    const colors = paletteOf((await read($, theme)) || undefined)
    const { Box, Text } = $.ui.resolve(e)
    const line = (text: string) => (
      <Text dimColor wrap="truncate-end">
        {text}
      </Text>
    )

    return (
      <Box flexDirection="column">
        {isWide
          ? bars.map(bar => (
              <Text wrap="truncate-end">
                {bar.label}{' '}
                {bar.parts.map(part => (
                  <Text
                    color={part.tone === 'dim' ? colors.dim : part.tone === 'mark' ? undefined : bar.hot ? colors.hot : colors.fill}
                    bold={part.tone === 'mark'}
                  >
                    {part.text}
                  </Text>
                ))}
                {'  '}
                {bar.value}
                {bar.note ? `  ${bar.note}` : ''}
              </Text>
            ))
          : line(usageLine(figures, time))}
        {others.slice(0, maxRows - (isWide ? bars.length : 1)).map(line)}
      </Box>
    )
  })
}
