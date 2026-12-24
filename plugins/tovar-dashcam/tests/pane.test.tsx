import { expect, mock, test } from 'claude-code/testing'

const NOW = 1_000_000
// A picture of one pixel.
const PNG = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='
const JOB = {
  v: 1, id: '999000-1', session: 's1', kind: 'sessions', title: 'Join 2 drives', state: 'running', startedAt: NOW - 60_000, updatedAt: NOW,
  steps: [
    { label: 'drive-one', value: 1, state: 'done', detail: '17:57, 1.94 GB' },
    { label: 'drive-two', value: 0.4, state: 'running', detail: 'GRMN0002.MP4 (2 of 5)' },
  ],
  warnings: ['GRMN1538.MP4 was broken. Recovered 2.3 s of it.'], outputs: [{ label: 'drive-one', path: 'C:\\v\\drive-one.mp4' }], preview: 'C:\\j\\999000-1.png', message: '',
}
const pane = (surface: string) => ({
  plugin: 'tovar-dashcam', component: 'Pane', requestId: 'dashcam', surface,
  props: { title: 'Dashcam', isFocused: false, bodyColumns: 60, placement: 'dock', scroll: { offset: 0, bodyRows: 40 }, view: {} },
}) as any
const COMMAND = 'python "C:\\p\\tovar-dashcam\\scripts\\dashcam.py" join F:\\ --out C:\\v'

// The hooks a test registers play the engine beneath the plugin.
function engine(on: any, files: Record<string, unknown> = { '999000-1.json': JOB }) {
  const seen = { opened: 0, ran: [] as string[][], folder: '', lists: 0 }
  on('env.get', (_: unknown, e: any) => ({ value: e.name === 'USERPROFILE' ? 'C:/Users/me' : undefined }))
  const clock = mock.clock(on, { now: NOW })
  on('session.id', () => ({ value: 's1' }))
  on('fs.list', (_: unknown, e: any) => {
    seen.folder = e.path
    seen.lists++
    return { value: Object.keys(files).map(name => ({ name, kind: 'file', size: 1, mtimeMs: 1, isLink: false })) }
  })
  on('fs.read', (_: unknown, e: any) => ({ value: e.as === 'bytes' ? { base64: PNG } : JSON.stringify(files[e.path.split(/[\\/]/).pop()]) }))
  on('command.register', () => ({ value: { command: 'dashcam' } }))
  on('ui.open', () => { seen.opened++; return { value: { isPlaced: true } } })
  on('process.run', (_: unknown, e: any) => { seen.ran.push(e.argv); return { value: { exitCode: 0, stdout: '', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } } })
  on('session.start', (_: unknown, e: any) => ({ cwd: e.cwd }))
  on('tool.call', () => ({ result: {} }))
  return Object.assign(seen, { clock })
}

test('a run opens the pane and shows progress, warnings and files on every surface', async ($, on) => {
  const seen = engine(on)
  await $.tool.call({ tool: 'Bash', command: COMMAND } as any)
  expect(seen.opened).toBe(1)
  expect(seen.folder.replace(/\\/g, '/')).toBe('C:/Users/me/.claude/tovar-dashcam/jobs')
  for (const surface of ['terminal', 'desktop', 'vscode', 'mobile']) {
    const ui = await $.ui.mount(pane(surface))
    const found = []
    for (const text of [/Working, 1:00/, /drive-one  17:57/, /2 of 5/, /Recovered 2.3 s/]) {
      found.push((await ui.find({ type: 'Text', text })) !== undefined)
    }
    found.push((await ui.find({ text: /drive-two\s*40%/ })) !== undefined, (await ui.find({ type: 'Image' })) !== undefined)
    expect([surface, ...found]).toEqual([surface, true, true, true, true, true, true])
    await ui.unmount()
  }
})

test('Show opens the file manager at the video', async ($, on) => {
  const seen = engine(on)
  await $.tool.call({ tool: 'PowerShell', command: COMMAND } as any)
  const ui = await $.ui.mount(pane('desktop'))
  await ui.press({ key: '999000-1:C:\\v\\drive-one.mp4' })
  expect(seen.ran).toEqual([['explorer.exe', '/select,C:\\v\\drive-one.mp4']])
  await ui.unmount()
})

test('other commands leave the pane closed, and runs of another session stay out', async ($, on) => {
  const seen = engine(on, { '999000-1.json': { ...JOB, session: 'other' } })
  await $.tool.call({ tool: 'Bash', command: 'ls' } as any)
  expect(seen.opened).toBe(0)
  await $.tool.call({ tool: 'Bash', command: COMMAND } as any)
  const ui = await $.ui.mount(pane('desktop'))
  expect((await ui.find({ type: 'Text' }))?.text).toBe('No dashcam runs in this session yet.')
  await ui.unmount()
})

test('the pane follows a run in the background, then stops looking', async ($, on) => {
  const files: Record<string, unknown> = {}
  const seen = engine(on, files)
  await $.tool.call({ tool: 'Bash', command: COMMAND } as any)
  const ui = await $.ui.mount(pane('desktop'))
  expect((await ui.find({ type: 'Text' }))?.text).toBe('No dashcam runs in this session yet.')

  files['999000-1.json'] = JOB
  await seen.clock.advance(1000)
  expect((await ui.find({ text: /drive-two\s*40%/ })) !== undefined).toBe(true)

  files['999000-1.json'] = { ...JOB, state: 'done', steps: JOB.steps.map(step => ({ ...step, value: 1, state: 'done' })) }
  await seen.clock.advance(1000)
  expect((await ui.find({ type: 'Text', text: /Done in 1:00/ })) !== undefined).toBe(true)

  await seen.clock.advance(60_000)
  const { lists } = seen
  await seen.clock.advance(60_000)
  expect(seen.lists).toBe(lists)
  await ui.unmount()
})
