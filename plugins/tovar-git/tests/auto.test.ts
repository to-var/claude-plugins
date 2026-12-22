import { expect, test } from 'claude-code/testing'

const RULES = '# the rules'
const LINE = '🚨 🤖 [Git auto mode: ON] 🚀'

// The hooks a test registers play the engine beneath the plugin.
function engine(on: any, hasRules = true) {
  const seen = { status: [] as (string | undefined)[], context: [] as (readonly string[] | undefined)[], reads: [] as string[] }
  on('ui.status', (_: unknown, e: any) => {
    seen.status.push(e.text)
    return { value: undefined }
  })
  on('fs.read', (_: unknown, e: any) => {
    seen.reads.push(e.path)
    if (!hasRules) throw new Error('no such file')
    return { value: RULES }
  })
  on('session.start', (_: unknown, e: any) => ({ cwd: e.cwd }))
  on('classic.SessionStart', () => ({}))
  on('prompt.submit', (_: unknown, e: any) => {
    seen.context.push(e.context)
    return { text: e.text }
  })
  return seen
}

const auto = ($: any, args = '') => $.command.run({ command: 'tovar-git:auto', args })
const say = ($: any, context?: string[]) => $.prompt.submit({ text: 'hi', wait: false, ...(context ? { context } : {}) })
const start = ($: any) => $.session.start({ cwd: '/', surface: 'terminal', isInteractive: true })
const classic = ($: any, source: string) => $.classic.SessionStart({ source })

test('it is off in a new session: no line, prompts untouched', async ($, on) => {
  const seen = engine(on)
  await start($)
  await say($)
  expect(seen.status).toEqual([])
  expect(seen.context).toEqual([undefined])
  expect((await auto($, 'status')).text).toBe('Git auto mode is OFF.')
})

test('on pins the warning, hands over the rules and reminds on each prompt', async ($, on) => {
  const seen = engine(on)
  const ran = await auto($, 'on')
  expect(ran.context).toEqual([RULES])
  expect(ran.text).toContain(LINE)
  expect(seen.status).toEqual([LINE])
  expect(seen.reads[0]).toMatch(/rules\.md$/)
  await say($, ['mine'])
  expect(seen.context[0]?.[0]).toBe('mine')
  expect(seen.context[0]?.[1]).toMatch(/^Git auto mode is ON.*rules\.md first\.$/)
})

test('off clears the warning and the reminder, and tells the model', async ($, on) => {
  const seen = engine(on)
  await auto($, 'on')
  const ran = await auto($, 'OFF ')
  expect(ran.context?.[0]).toMatch(/auto mode OFF/)
  expect(seen.status).toEqual([LINE, undefined])
  await say($)
  expect(seen.context).toEqual([undefined])
})

test('no word switches it, an unknown word changes nothing', async ($, on) => {
  engine(on)
  await auto($)
  expect((await auto($, 'status')).text).toBe('Git auto mode is ON.')
  expect((await auto($, 'of')).text).toMatch(/^Use /)
  expect((await auto($, 'status')).text).toBe('Git auto mode is ON.')
  await auto($)
  expect((await auto($, 'status')).text).toBe('Git auto mode is OFF.')
})

test('a reload keeps it on and pins the line again', async ($, on) => {
  const seen = engine(on)
  await auto($, 'on')
  await start($)
  expect(seen.status).toEqual([LINE, LINE])
})

for (const source of ['clear', 'resume']) {
  test(`${source} turns it off`, async ($, on) => {
    const seen = engine(on)
    await auto($, 'on')
    await classic($, source)
    expect(seen.status).toEqual([LINE, undefined])
    expect((await auto($, 'status')).text).toBe('Git auto mode is OFF.')
  })
}

test('a compaction keeps it on', async ($, on) => {
  engine(on)
  await auto($, 'on')
  await classic($, 'compact')
  expect((await auto($, 'status')).text).toBe('Git auto mode is ON.')
})

test('without its rules file it does not turn on', async ($, on) => {
  const seen = engine(on, false)
  await auto($, 'on').catch(() => undefined)
  expect(seen.status).toEqual([])
  expect((await auto($, 'status')).text).toBe('Git auto mode is OFF.')
})
