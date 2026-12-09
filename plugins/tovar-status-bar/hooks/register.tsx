import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Cache, Graph, Project, Pull, Spender, Usage } from '../types'
import {
  cachePercent, countFiles, countTokens, diffOf, figuresOf, figuresWidth, graphLine, graphOf, modelName,
  prOf, projectOf, tokenLine,
} from './lib'

const usage = atom({ plugin: 'tovar-status-bar', key: 'usage' } as const, null as Usage | null)
const graph = atom({ plugin: 'tovar-status-bar', key: 'graph' } as const, null as Graph | null)
const spenders = atom({ plugin: 'tovar-status-bar', key: 'spenders' } as const, [] as Spender[])

const STATUS = ['codegraph', 'status', '--json']
const FILES = ['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z']
const BRANCH = ['git', 'status', '--porcelain', '--branch']
const DIFF = ['git', 'diff', '--shortstat', 'HEAD']
const PULL = ['gh', 'pr', 'view', '--json', 'number,state,isDraft,reviewDecision']
const REVIEW: Record<string, string | undefined> = { approved: 'green', 'changes requested': 'red', pending: 'yellow' }
// The figures of the token row: a count before a separator, a mark or the end.
const COUNT = /(\d+(?:\.\d)?[kM]?(?= \(running\)| \||$))/
// The files that say a project uses a tool.
const PYTHON = /(\.py|(^|\/)(pyproject\.toml|requirements\.txt))$/
const NODE = /(^|\/)(package\.json|\.nvmrc)$/

const project = atom({ plugin: 'tovar-status-bar', key: 'project' } as const, null as Project | null)
const pull = atom({ plugin: 'tovar-status-bar', key: 'pull' } as const, null as Pull | null)
const cache = atom({ plugin: 'tovar-status-bar', key: 'cache' } as const, { read: 0, total: 0 } as Cache)

// A process that cannot start throws; the caller treats that like a failure.
async function run($: EngineInterface, argv: string[]) {
  try {
    return await $.process.run(argv)
  } catch {
    return null
  }
}

// The file list of the repository, or null when git gives none.
async function readFiles($: EngineInterface) {
  const files = await run($, FILES)
  return files && files.exitCode === 0 ? files : null
}

async function readGraph($: EngineInterface, files: Awaited<ReturnType<typeof readFiles>>): Promise<Graph> {
  // On Windows codegraph is a .cmd file, which only a shell can start.
  const status = (await run($, STATUS)) ?? (await run($, ['cmd', '/c', ...STATUS]))
  if (!status || (status.exitCode !== 0 && !status.stdout.trim())) return { state: 'missing' }
  const count = files && !files.isStdoutTruncated ? countFiles(files.stdout) : undefined
  return graphOf(status.stdout, count)
}

// The first of these commands that runs, as its version without the tool name.
async function versionOf($: EngineInterface, ...tools: string[]) {
  for (const tool of tools) {
    const found = await run($, [tool, '--version'])
    if (found && found.exitCode === 0) return found.stdout.trim().replace(/^Python /, '') || undefined
  }
  return undefined
}

async function readProject($: EngineInterface, files: Awaited<ReturnType<typeof readFiles>>): Promise<Project> {
  const folder = (await $.session.cwd()).split(/[\\/]/).filter(Boolean).pop() ?? '/'
  const status = await run($, BRANCH)
  const venv = (await $.env.get('VIRTUAL_ENV'))?.split(/[\\/]/).filter(Boolean).pop()
  const diff = await run($, DIFF)
  const names = files?.stdout.split('\0') ?? []
  return {
    folder,
    ...projectOf(status && status.exitCode === 0 ? status.stdout : ''),
    ...diffOf(diff && diff.exitCode === 0 ? diff.stdout : ''),
    venv,
    python: venv || names.some(name => PYTHON.test(name)) ? await versionOf($, 'python', 'python3') : undefined,
    node: names.some(name => NODE.test(name)) ? await versionOf($, 'node') : undefined,
  }
}

// gh asks the server, so nothing waits on it. The branch is kept with the
// answer: an answer for another branch does not show.
async function readPull($: EngineInterface, branch: string) {
  const out = await run($, PULL)
  const found = out && out.exitCode === 0 ? prOf(out.stdout) : undefined
  await update($, pull, () => (found ? { branch, ...found } : null))
}

// What the project and codegraph rows show, read again after each turn.
async function refresh($: EngineInterface) {
  const files = await readFiles($)
  const nextProject = await readProject($, files)
  await update($, project, () => nextProject)
  const { branch } = nextProject
  if (branch) void readPull($, branch).catch(error => $.ui.log(`tovar-status-bar: ${error}`))
  const nextGraph = await readGraph($, files)
  await update($, graph, () => nextGraph)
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
      await refresh($)
    } catch (error) {
      $.ui.log(`tovar-status-bar: ${error}`)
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
      const used = e.agentId ? undefined : e.usage
      if (used) {
        const read = used.cache_read_input_tokens ?? 0
        const total = used.input_tokens + read + (used.cache_creation_input_tokens ?? 0)
        await update($, cache, old => ({ read: old.read + read, total: old.total + total }))
      }
      const label = id === 'main' ? 'main' : await labelOf($, id)
      await update($, spenders, list => {
        const old = list.find(s => s.id === id)
        if (!old && !tokens) return list
        const entry = { id, label: old?.label ?? label, tokens: (old?.tokens ?? 0) + tokens, running: false }
        return [...list.filter(s => s.id !== id), entry]
      })
      if (!e.agentId) {
        await refresh($)
      }
    } catch (error) {
      $.ui.log(`tovar-status-bar: ${error}`)
    }
    return result
  })

  on('classic.SessionStart', async ($, e, next) => {
    if (e.source === 'clear') {
      await update($, spenders, () => [])
      await update($, cache, () => ({ read: 0, total: 0 }))
    }
    return next(e)
  })

  on('ui.render', { component: 'StatusLine' }, async ($, e, next) => {
    const [now, codegraph, spent] = [await read($, usage), await read($, graph), await read($, spenders)]
    const where = await read($, project)
    const request = await read($, pull)
    const hit = cachePercent(await read($, cache))
    const { maxRows, columns } = e.props
    if (maxRows < 1 || (!now && !codegraph && !where && !spent.length)) return next(e)

    const time = await $.clock.now()
    const model = where ? modelName(await $.session.model()) : ''
    const figures = now ?? { limits: [] }
    // The cache group follows the tokens group, which takes 14 columns around
    // its body.
    const cached = hit === undefined ? '' : `${hit}%`
    const room = columns - 14 - (cached ? ' 💾 [cache | ]'.length + 1 + cached.length : 0)
    const groups = figuresOf(figures, time)
    // The usage row leaves the reset times out when it does not fit.
    const isWide = figuresWidth(groups) <= columns
    const { Box, Text } = $.ui.resolve(e)
    // A group is flat pieces of its row: dim brackets around a bold label.
    const group = (icon: string, label: string, content: any[]) => [
      `${icon} `,
      <Text dimColor>[</Text>,
      <Text bold>{label}</Text>,
      <Text dimColor> | </Text>,
      ...content,
      <Text dimColor>]</Text>,
    ]
    const colored = (color: string | undefined, text: string) => <Text color={color}>{text}</Text>
    // The project row keeps the colors of the claude-hud status line.
    const projectRow = (at: Project) => (
      <Text wrap="truncate-end">
        🤖 <Text color="cyan">[{model}]</Text> │ 📁 <Text color="yellow">{at.folder}</Text>
        {at.branch
          ? [
              ' ',
              colored('magenta', 'git:('),
              colored('cyan', `${at.branch}${at.dirty ? '*' : ''}`),
              at.ahead ? colored('cyan', ` ↑${at.ahead}`) : '',
              at.behind ? colored('cyan', ` ↓${at.behind}`) : '',
              colored('magenta', ')'),
            ]
          : ''}
        {at.added ? [' ', colored('green', `+${at.added}`)] : ''}
        {at.removed ? [' ', colored('red', `-${at.removed}`)] : ''}
        {request && request.branch === at.branch
          ? [' │ 🔀 ', `PR #${request.number} `, colored(REVIEW[request.review], request.review)]
          : ''}
        {at.python ? [' │ 🐍 ', colored('blue', at.python), at.venv ? ` (${at.venv})` : ''] : ''}
        {at.node ? [' │ ⬢ ', colored('green', at.node)] : ''}
      </Text>
    )
    const usageRow = (
      <Text wrap="truncate-end">
        {groups.flatMap((figure, i) => {
          // The mark of a figure that needs attention keeps the figure's color.
          const note = isWide && figure.note ? figure.note : ''
          return [
            i ? ' ' : '',
            ...group(figure.icon, figure.label, [
              colored(figure.color, figure.value),
              ...(note ? [<Text dimColor> | </Text>, <Text italic dimColor>{note}</Text>] : []),
            ]),
          ]
        })}
      </Text>
    )
    const graphRow = codegraph ? (
      <Text wrap="truncate-end">
        {group(
          '🔍',
          'codegraph',
          graphLine(codegraph)
            .split(' | ')
            .flatMap((part, i) => [i ? ' | ' : '', colored(part.endsWith('changed') ? 'yellow' : undefined, part)]),
        )}
      </Text>
    ) : null
    const tokenRow = (
      <Text wrap="truncate-end">
        {group(
          '🔢',
          'tokens',
          tokenLine(spent, room)
            .split(COUNT)
            // The split keeps each count at an odd place.
            .map((part, i) => (i % 2 ? colored('cyan', part) : part)),
        )}
        {cached ? [' ', ...group('💾', 'cache', [colored('cyan', cached)])] : ''}
      </Text>
    )
    const rows = [...(where ? [projectRow(where)] : []), usageRow, ...(graphRow ? [graphRow] : []), tokenRow]

    // With one row only, the usage figures matter most.
    return <Box flexDirection="column">{maxRows === 1 ? usageRow : rows.slice(0, maxRows)}</Box>
  })
}
