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
  plugin: 'status-bar', component: 'StatusLine', surface: 'terminal',
  props: { text: null, isManaged: false, isWorking: false, maxRows, columns },
}) as const

type Setup = { limits?: unknown[]; run?: (argv: readonly string[]) => unknown; set?: string }

// The hooks a test registers play the engine beneath the plugin.
function engine(on: any, { limits = LIMITS, run, set }: Setup = {}) {
  const calls: string[] = []
  on('env.get', (_: unknown, e: any) => ({ value: e.name === 'CLAUDE_CONFIG_DIR' ? '/c' : undefined }))
  on('fs.list', () => ({ value: [] }))
  on('fs.read', (_: unknown, e: any) => {
    if (set && /customize.settings.json$/.test(e.path)) return { value: JSON.stringify({ format: 1, spinner: { set } }) }
    throw new Error('missing')
  })
  on('clock.now', () => ({ value: NOW }))
  on('session.usage', () => ({ value: { startedAt: NOW, context: { window: 200000, percent: 42 }, rateLimits: limits } }))
  on('agent.list', () => ({ value: [] }))
  on('process.run', (_: unknown, e: any) => {
    calls.push(e.argv.join(' '))
    return run ? run(e.argv) : ran(e.argv[0] === 'git' ? FILES : STATUS)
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

const USAGE = '▐ Context ▕━━▶╌╌╌▏ 42% ▌ ▐ Usage ▕━▶╌│╌╌▏ 18% 2h 10m ▌ ▐ Weekly ▕━▶╌│╌╌▏ 31% 3d 4h ▌'
const SHORT = '▐ Context 42% ▌ ▐ Usage 18% 2h 10m ▌ ▐ Weekly 31% 3d 4h ▌'
const GRAPH = '▐ codegraph ▕ 135 indexed | 14 not indexed | 2 changed ▏▌'
const tokens = (body: string) => `▐ tokens ▕ ${body} ▏▌`

// The rows of the drawing: each outer Text, not the colored parts inside it.
async function rows($: any, maxRows?: number, columns?: number) {
  const ui = await $.ui.mount(bar(maxRows, columns))
  const found = (await ui.findAll({ type: 'Text' })).map((t: any) => t.text).filter((t: string) => /^(▐ (Context|Usage|Weekly|codegraph|tokens) |engine)/.test(t))
  await ui.unmount()
  return found
}

test('three rows after a turn', async ($, on) => {
  engine(on)
  await start($)
  await done($, 84200)
  expect(await rows($)).toEqual([
    USAGE,
    GRAPH,
    tokens('main 84.2k'),
  ])
})

test('subagent tokens are listed apart from main', async ($, on) => {
  engine(on)
  await start($)
  await spawn($)
  expect((await rows($))[2]).toBe(tokens('Banjo (running)'))
  await done($, 1000, 'a1')
  await done($, 500, 'a1')
  await done($, 200)
  expect((await rows($))[2]).toBe(tokens('Banjo 1.5k | main 200'))
})

test('a turn without usage adds nothing', async ($, on) => {
  engine(on)
  await start($)
  await done($, null)
  expect((await rows($))[2]).toBe(tokens('-'))
})

test('clear empties the token list', async ($, on) => {
  engine(on)
  await start($)
  await done($, 200)
  await $.classic.SessionStart({ source: 'clear' })
  expect((await rows($))[2]).toBe(tokens('-'))
})

test('codegraph falls back to cmd', async ($, on) => {
  engine(on, {
    run: argv => {
      if (argv[0] === 'codegraph') throw new Error('ENOENT')
      return ran(argv[0] === 'git' ? FILES : STATUS)
    },
  })
  await start($)
  expect((await rows($))[1]).toBe(GRAPH)
})

test('no codegraph says not installed', async ($, on) => {
  engine(on, {
    run: argv => {
      if (argv[0] === 'codegraph') throw new Error('ENOENT')
      return ran('', 1)
    },
  })
  await start($)
  expect((await rows($))[1]).toBe('▐ codegraph ▕ not installed ▏▌')
})

test('failed git leaves not indexed out', async ($, on) => {
  engine(on, { run: argv => (argv[0] === 'git' ? ran('', 128) : ran(STATUS)) })
  await start($)
  expect((await rows($))[1]).toBe('▐ codegraph ▕ 135 indexed | 2 changed ▏▌')
})

test('no rate limits leaves usage and weekly out', async ($, on) => {
  engine(on, { limits: [] })
  await start($)
  expect((await rows($))[0]).toBe('▐ Context ▕━━▶╌╌╌▏ 42% ▌')
  expect((await rows($))[1]).toMatch(/^▐ codegraph /)
  expect((await rows($, 5, 40))[0]).toBe('▐ Context ▕━━▶╌╌╌▏ 42% ▌')
})

test('one row draws only the bar row', async ($, on) => {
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

test('a narrow terminal shows values without bars', async ($, on) => {
  engine(on)
  await start($)
  expect((await rows($, 5, 84))[0]).toBe(USAGE)
  expect((await rows($, 5, 83))[0]).toBe(SHORT)
  expect(await rows($, 1, 83)).toEqual([SHORT])
})

test('the bar takes the colors of the active set', async ($, on) => {
  engine(on, { set: 'smash-bros' })
  await start($)
  const ui = await $.ui.mount(bar())
  expect((await ui.find({ type: 'Text', text: /^━━▶$/ }))?.props.color).toBe('#0165da')
  await ui.unmount()
})

test('groups take their section color and bold values', async ($, on) => {
  engine(on, { set: 'smash-bros' })
  await start($)
  const ui = await $.ui.mount(bar())
  const label = await ui.find({ type: 'Text', text: /^ Context $/ })
  expect([label?.props.backgroundColor, label?.props.color]).toEqual(['#0165da', '#ffffff'])
  expect((await ui.find({ type: 'Text', text: /^ Weekly $/ }))?.props.color).toBe('#000000')
  expect((await ui.find({ type: 'Text', text: /^42%$/ }))?.props.bold).toBe(true)
  await ui.unmount()
})

test('a narrow row turns only a hot group', async ($, on) => {
  engine(on, { set: 'smash-bros', limits: [{ ...LIMITS[0], percentUsed: 90 }, { ...LIMITS[1], percentUsed: 1 }] })
  await start($)
  const ui = await $.ui.mount(bar(5, 40))
  const hot = await ui.find({ type: 'Text', text: /^ Usage $/ })
  expect([hot?.props.backgroundColor, hot?.props.color]).toEqual(['#ff0000', '#000000'])
  expect((await ui.find({ type: 'Text', text: /^ Weekly $/ }))?.props.backgroundColor).toBe('#e69903')
  await ui.unmount()
})

test('the token row folds agents inside the width', async ($, on) => {
  engine(on)
  await start($)
  await spawn($)
  await done($, 1500, 'a1')
  await done($, 200)
  expect((await rows($, 5, 35))[2]).toBe(tokens('Banjo 1.5k | main 200'))
  const folded = (await rows($, 5, 34))[2]
  expect(folded).toBe(tokens('Banjo 1.5k | +1 more'))
  expect(folded.length).toBe(34)
})
