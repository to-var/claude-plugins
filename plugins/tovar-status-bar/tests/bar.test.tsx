import { expect, test } from 'claude-code/testing'

const NOW = Date.parse('2026-11-28T12:00:00Z')
const LIMITS = [
  { kind: 'five_hour', percentUsed: 18, resetsAt: new Date(NOW + 130 * 60_000).toISOString() },
  { kind: 'seven_day', percentUsed: 31, resetsAt: new Date(NOW + 76 * 3_600_000).toISOString() },
]
const STATUS = JSON.stringify({ initialized: true, fileCount: 135, pendingChanges: { added: 0, modified: 2, removed: 0 } })
const FILES = 'f\0'.repeat(149)
const ran = (stdout: string, exitCode = 0) => ({ value: { exitCode, stdout, stderr: '', isStdoutTruncated: false, isStderrTruncated: false } })
const usage = (input: number) => ({ model: 'm', input_tokens: input, output_tokens: 0, cache_read_input_tokens: 9999, cache_creation_input_tokens: 0 })
const bar = (maxRows = 5, columns = 100) => ({
  plugin: 'tovar-status-bar', component: 'StatusLine', surface: 'terminal',
  props: { text: null, isManaged: false, isWorking: false, maxRows, columns },
}) as const

type Setup = { limits?: unknown[]; run?: (argv: readonly string[]) => unknown; files?: string; venv?: string; head?: string; diff?: string; pr?: string }

type Git = { files: string; head: string; diff: string; pr?: string }
const answers = ({ files, head, diff, pr }: Git) => (argv: readonly string[]) => {
  if (argv[0] === 'git') {
    if (argv[1] === 'diff') return ran(diff)
    return ran(argv[1] === 'status' ? head : files)
  }
  if (argv[0] === 'gh') return pr ? ran(pr) : ran('', 1)
  if (argv[0] === 'python') return ran('Python 3.11.15\n')
  if (argv[0] === 'node') return ran('v24.14.1\n')
  return ran(STATUS)
}

// The hooks a test registers play the engine beneath the plugin.
function engine(on: any, { limits = LIMITS, run, files = FILES, venv, head = '## main\n M a\n', diff = '', pr }: Setup = {}) {
  const calls: string[] = []
  on('session.cwd', () => ({ value: 'C:\\Users\\me\\app' }))
  on('session.model', () => ({ value: 'claude-sonnet-5-5' }))
  on('env.get', (_: unknown, e: any) => ({ value: e.name === 'VIRTUAL_ENV' ? venv : undefined }))
  on('clock.now', () => ({ value: NOW }))
  on('session.usage', () => ({ value: { startedAt: NOW, context: { window: 200000, percent: 42 }, rateLimits: limits } }))
  on('agent.list', () => ({ value: [] }))
  on('process.run', (_: unknown, e: any) => {
    calls.push(e.argv.join(' '))
    return (run ?? answers({ files, head, diff, pr }))(e.argv)
  })
  on('session.start', (_: unknown, e: any) => ({ cwd: e.cwd }))
  on('turn.complete', (_: unknown, e: any) => ({ text: e.answer }))
  on('agent.spawn', () => ({ model: 'm', agentId: 'a1' }))
  on('classic.SessionStart', () => ({}))
  on('ui.render', ($: any, e: any) => {
    const { Text } = $.ui.resolve(e)
    return <Text>engine</Text>
  })
  return calls
}

const start = ($: any) => $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
const done = ($: any, tokens: number | null, agentId?: string) =>
  $.turn.complete({
    answer: '', durationMs: 1, isAborted: false, turnId: 't', reason: 'answer',
    ...(agentId ? { agentId } : {}), ...(tokens === null ? {} : { usage: usage(tokens) }),
  })
const spawn = ($: any) =>
  $.agent.spawn({ tool_use_id: 'u', prompt: 'p', description: 'Banjo', subagentType: 'claude', provider: { kind: 'engine' }, parentModel: 'm', background: true, fork: false })

const USAGE = '🧠 [Context | 42%] ⚡ [Usage | 18% | 2h 10m] 📅 [Weekly Usage | 31% | 3d 4h]'
const SHORT = '🧠 [Context | 42%] ⚡ [Usage | 18%] 📅 [Weekly Usage | 31%]'
const GRAPH = '🔍 [codegraph | 135 indexed | 14 not indexed | 2 changed]'
const tokens = (body: string) => `🔢 [tokens | ${body}]`
// The columns the full usage row takes: the lightning emoji is one character, two columns.
const WIDE = USAGE.length + 1
const PROJECT = '🤖 [Sonnet 5.5] │ 📁 app git:(main*)'

// The rows of the drawing: each outer Text, not the colored parts inside it.
async function rows($: any, maxRows?: number, columns?: number) {
  const ui = await $.ui.mount(bar(maxRows, columns))
  const found = (await ui.findAll({ type: 'Text' })).map((t: any) => t.text).filter((t: string) => /^(🤖|🧠|🔍|🔢|engine)/u.test(t))
  await ui.unmount()
  return found
}

test('three rows after a turn', async ($, on) => {
  engine(on)
  await start($)
  await done($, 84200)
  expect(await rows($)).toEqual([
    PROJECT,
    USAGE,
    GRAPH,
    `${tokens('main 84.2k')} 💾 [cache | 11%]`,
  ])
})

test('subagent tokens are listed apart from main', async ($, on) => {
  engine(on)
  await start($)
  await spawn($)
  expect((await rows($))[3]).toContain(tokens('Banjo (running)'))
  await done($, 1000, 'a1')
  await done($, 500, 'a1')
  await done($, 200)
  expect((await rows($))[3]).toContain(tokens('Banjo 1.5k | main 200'))
})

test('a turn without usage adds nothing', async ($, on) => {
  engine(on)
  await start($)
  await done($, null)
  expect((await rows($))[3]).toBe(tokens('-'))
})

test('clear empties the token list', async ($, on) => {
  engine(on)
  await start($)
  await done($, 200)
  await $.classic.SessionStart({ source: 'clear' })
  expect((await rows($))[3]).toBe(tokens('-'))
})

test('codegraph falls back to cmd', async ($, on) => {
  engine(on, {
    run: argv => {
      if (argv[0] === 'codegraph') throw new Error('ENOENT')
      return ran(argv[0] === 'git' ? FILES : STATUS)
    },
  })
  await start($)
  expect((await rows($))[2]).toBe(GRAPH)
})

test('no codegraph says not installed', async ($, on) => {
  engine(on, {
    run: argv => {
      if (argv[0] === 'codegraph') throw new Error('ENOENT')
      return ran('', 1)
    },
  })
  await start($)
  expect((await rows($))[2]).toBe('🔍 [codegraph | not installed]')
})

test('failed git leaves not indexed out', async ($, on) => {
  engine(on, { run: argv => (argv[0] === 'git' ? ran('', 128) : ran(STATUS)) })
  await start($)
  expect((await rows($))[2]).toBe('🔍 [codegraph | 135 indexed | 2 changed]')
})

test('no rate limits leaves usage and weekly out', async ($, on) => {
  engine(on, { limits: [] })
  await start($)
  expect((await rows($))[1]).toBe('🧠 [Context | 42%]')
  expect((await rows($))[2]).toMatch(/^🔍 /u)
  expect((await rows($, 5, 40))[1]).toBe('🧠 [Context | 42%]')
})

test('one row draws only the usage row', async ($, on) => {
  engine(on)
  await start($)
  expect(await rows($, 1)).toEqual([USAGE])
})

test('drawing runs no process', async ($, on) => {
  const calls = engine(on)
  await start($)
  const before = calls.length
  await rows($)
  await rows($)
  expect(calls.length).toBe(before)
})

test('a narrow terminal leaves the reset times out', async ($, on) => {
  engine(on)
  await start($)
  expect((await rows($, 5, WIDE))[1]).toBe(USAGE)
  expect((await rows($, 5, WIDE - 1))[1]).toBe(SHORT)
  expect(await rows($, 1, 20)).toEqual([SHORT])
})

test('there are no progress bars', async ($, on) => {
  engine(on)
  await start($)
  expect((await rows($)).join('')).not.toMatch(/[━╌▶▕▏▐▌]/)
})

test('labels are bold and plain, figures take their level color', async ($, on) => {
  engine(on)
  await start($)
  await done($, 200)
  const ui = await $.ui.mount(bar())
  const props = async (text: RegExp) => (await ui.find({ type: 'Text', text }))?.props
  for (const label of [/^Context$/, /^codegraph$/]) {
    expect([(await props(label))?.bold, (await props(label))?.color]).toEqual([true, undefined])
  }
  expect([(await props(/^2h 10m$/))?.italic, (await props(/^2h 10m$/))?.dimColor]).toEqual([true, true])
  expect((await props(/^\[$/))?.dimColor).toBe(true)
  expect((await props(/^42%$/))?.color).toBe('green')
  expect((await props(/^18%$/))?.color).toBe('green')
  expect((await props(/^2 changed$/))?.color).toBe('yellow')
  expect((await props(/^200$/))?.color).toBe('cyan')
  for (const found of await ui.findAll({ type: 'Text' })) {
    expect((found as any).props.backgroundColor).toBe(undefined)
  }
  await ui.unmount()
})

test('only a figure ahead of pace is marked', async ($, on) => {
  engine(on, { limits: [{ ...LIMITS[0], percentUsed: 90 }, { ...LIMITS[1], percentUsed: 1 }] })
  await start($)
  expect((await rows($))[1]).toBe('🧠 [Context | 42%] ⚡ [Usage | 90% ! | 2h 10m] 📅 [Weekly Usage | 1% | 3d 4h]')
})

test('the token row folds agents inside the width', async ($, on) => {
  engine(on)
  await start($)
  await spawn($)
  await done($, 1500, 'a1')
  await done($, 200)
  expect((await rows($, 5, 53))[3]).toContain(tokens('Banjo 1.5k | main 200'))
  const folded = (await rows($, 5, 52))[3]
  expect(folded).toContain(tokens('Banjo 1.5k | +1 more'))
  expect(folded).toContain('💾')
})

test('python and node show only when the project uses them', async ($, on) => {
  engine(on, { files: 'a.py\0web/package.json\0' })
  await start($)
  expect((await rows($))[0]).toBe(`${PROJECT} │ 🐍 3.11.15 │ ⬢ v24.14.1`)
})

test('an active venv shows python with its name', async ($, on) => {
  engine(on, { venv: 'C:\\work\\.venv' })
  await start($)
  expect((await rows($))[0]).toBe(`${PROJECT} │ 🐍 3.11.15 (.venv)`)
})

test('a folder without git shows the model and folder', async ($, on) => {
  engine(on, { run: argv => (argv[0] === 'git' ? ran('', 128) : ran(STATUS)) })
  await start($)
  expect((await rows($))[0]).toBe('🤖 [Sonnet 5.5] │ 📁 app')
})

test('the project row has the old colors', async ($, on) => {
  engine(on, { files: 'a.py\0package.json\0' })
  await start($)
  const ui = await $.ui.mount(bar())
  const color = async (text: RegExp) => (await ui.find({ type: 'Text', text }))?.props.color
  expect(await color(/^\[Sonnet 5\.5\]$/)).toBe('cyan')
  expect(await color(/^app$/)).toBe('yellow')
  expect(await color(/^git:\($/)).toBe('magenta')
  expect(await color(/^main\*$/)).toBe('cyan')
  expect(await color(/^3\.11\.15$/)).toBe('blue')
  expect(await color(/^v24\.14\.1$/)).toBe('green')
  await ui.unmount()
})

test('two rows keep the project and usage rows', async ($, on) => {
  engine(on)
  await start($)
  expect(await rows($, 2)).toEqual([PROJECT, USAGE])
})

// Waits in real time for the pull request, which nothing waits on.
const shows = async ($: any, text: RegExp) => {
  for (let i = 0; i < 100; i += 1) {
    const row = (await rows($))[0] ?? ''
    if (text.test(row)) return row
    await new Promise(wake => setTimeout(wake, 5))
  }
  return (await rows($))[0]
}

test('commits, changed lines and the pull request show', async ($, on) => {
  engine(on, {
    head: '## main...origin/main [ahead 4, behind 1]\n M a\n',
    diff: ' 1 file changed, 120 insertions(+), 34 deletions(-)\n',
    pr: JSON.stringify({ number: 12, state: 'OPEN', isDraft: false, reviewDecision: 'APPROVED' }),
  })
  await start($)
  const want = '🤖 [Sonnet 5.5] │ 📁 app git:(main* ↑4 ↓1) +120 -34 │ 🔀 PR #12 approved'
  expect(await shows($, /PR #12/)).toBe(want)
})

test('the cache share adds up over main turns and clears', async ($, on) => {
  engine(on)
  await start($)
  await $.turn.complete({
    answer: '', durationMs: 1, isAborted: false, turnId: 't', reason: 'answer',
    usage: { model: 'm', input_tokens: 5, output_tokens: 1, cache_read_input_tokens: 92, cache_creation_input_tokens: 3 },
  } as never)
  expect((await rows($))[3]).toBe(`${tokens('main 9')} 💾 [cache | 92%]`)
  await $.classic.SessionStart({ source: 'clear' } as never)
  expect((await rows($))[3]).toBe(tokens('-'))
})

