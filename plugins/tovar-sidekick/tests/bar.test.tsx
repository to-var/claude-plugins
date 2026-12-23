import { expect, mock, test } from 'claude-code/testing'
import type { TestBody } from 'claude-code/testing'

import { BARS } from '../hooks/bars'

const SURFACES = ['terminal', 'desktop'] as const

const esc = (text: string): string => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

const band = (surface: (typeof SURFACES)[number]) => ({
  plugin: 'tovar-sidekick',
  surface,
  component: 'AbovePrompt' as const,
  props: {
    hasSurvey: false,
    isWorking: false,
    maxRows: 20,
    bodyColumns: 80,
    scroll: { bodyRows: 20, offset: 0 },
    view: {},
  } as never,
})

const USAGE = { input_tokens: 0, output_tokens: 0, cache_creation_input_tokens: 0, cache_read_input_tokens: 0 }

const TURN_END = { reason: 'answer', answer: 'Fixed the token check.', durationMs: 1000, isAborted: false, turnId: 't1' }

// Waits in real time for work a pending tool call left running, which the
// mocked clock's settle does not wait for.
const until = async (ok: () => boolean): Promise<void> => {
  for (let i = 0; i < 200 && !ok(); i += 1) {
    await new Promise(done => setTimeout(done, 5))
  }
}

// Looks again until the text is drawn: the model's answer reaches the drawing
// a moment after the model was asked.
const findSoon = async <T,>(find: () => Promise<T | undefined>): Promise<T | undefined> => {
  let found = await find()
  for (let i = 0; i < 200 && found === undefined; i += 1) {
    await new Promise(done => setTimeout(done, 5))
    found = await find()
  }
  return found
}

// Holds a tool call open until `answer` runs. Answer it before the test ends:
// a call left open fails after the test, with nothing to catch it.
const openCall = (on: Parameters<TestBody>[1]): { answer: () => void } => {
  const held = { answer: (): void => undefined }
  on('tool.call', () => new Promise(done => { held.answer = () => done({ result: 'Postgres' } as never) }))
  return held
}

// The bar's two lines: the name, then what the character says in first person.
const TITLE = /^\S+ [^↳]+:$/
const THINKING = /^- \(?I'm /
const SAID = /^- (?!\(?I'm )/

// The sum-up call a prompt starts, told apart from the narrations by its rules.
const isGist = (e: { system?: unknown }): boolean => String(e.system).includes('Sum up what you are about to do')
const NO_GIST = { value: { isAnswered: false, reason: 'aborted', usage: USAGE } } as never

const SESSION = { cwd: '/tmp', surface: 'terminal', isInteractive: true }

test('off draws nothing and never calls the model', { options: { bar: 'off' } }, async ($, on) => {
  let calls = 0
  const clock = mock.clock(on)
  on('model.complete', () => {
    calls += 1
    return { value: { isAnswered: true, text: 'x', usage: USAGE } } as never
  })
  on('command.register', ($, e) => ({ value: { command: e.name } }) as never)
  on('session.start', ($, e) => ({ cwd: e.cwd }))
  on('prompt.submit', ($, e) => ({ text: e.text }))
  on('turn.complete', ($, e) => ({ text: e.answer }))
  // What sits beneath the bar: it draws nothing, so anything found is ours.
  on('ui.render', ($, e) => {
    const { Box } = $.ui.resolve(e)
    return <Box />
  })
  await $.session.start(SESSION as never)
  await $.prompt.submit({ text: 'hi' } as never)
  await $.turn.complete(TURN_END as never)
  await clock.settle()
  for (const surface of SURFACES) {
    const ui = await $.ui.mount(band(surface))
    expect(await ui.find({ type: 'Text', text: /^- / })).toBeUndefined()
    expect(await ui.find({ type: 'Text', text: /tool calls|first prompt/ })).toBeUndefined()
    await ui.unmount()
  }
  const ran = await $.command.run({ command: 'tovar-sidekick:narrate', args: '' } as never)
  expect(ran.text).toContain('No bar is on')
  expect(calls).toBe(0)
})

// The engine itself reads a Bar value outside the manifest's options as the
// default, so a made-up name (or an object key like toString) never reaches
// the plugin; the plugin's own guard is covered in flight.test.ts.
for (const wanted of ['no-such-bar', 'toString']) {
  test(`an unknown Bar value ${wanted} reads as the default bar`, { options: { bar: wanted } }, async $ => {
    const smash = BARS['smash-bros']!.calm.map(c => esc(c.name)).join('|')
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ type: 'Text', text: new RegExp(`(${smash}):$`) })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /undefined/ })).toBeUndefined()
      await ui.unmount()
    }
  })
}

for (const bar of Object.keys(BARS)) {
  const roster = BARS[bar]!
  // One character serves the whole session, from any group.
  const EVERYONE = [...roster.calm, ...roster.working, ...roster.burning]
  const ANY = `(${EVERYONE.map(c => esc(c.name)).join('|')})`
  const CALM = ANY
  const WORKING = ANY
  const BURNING = ANY
  const CALM_SIZE = EVERYONE.length

  test(`${bar}: an idle character thinks before the first prompt`, { options: { bar } }, async $ => {
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ type: 'Text', text: new RegExp(`${CALM}:$`) })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /waiting for your first prompt/ })).toBeDefined()
      await ui.unmount()
    }
  })

  test(`${bar}: a working character shows while a turn runs`, { options: { bar } }, async ($, on) => {
    mock.clock(on)
    on('prompt.submit', ($, e) => ({ text: e.text }))
    await $.prompt.submit({ text: 'hi' } as never)
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ type: 'Text', text: new RegExp(`${WORKING}:$`) })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /0 tool calls so far/ })).toBeDefined()
      await ui.unmount()
    }
  })

  test(`${bar}: a failed tool call brings on a burning character`, { options: { bar, narrate: false } }, async ($, on) => {
    mock.clock(on)
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('tool.call', () => ({ result: 'exit 1', isError: true }) as never)
    on('turn.complete', ($, e) => ({ text: e.answer }))
    await $.prompt.submit({ text: 'run the tests' } as never)
    await $.tool.call({ tool: 'Bash', command: 'false', tool_use_id: 'u1' } as never)
    await $.turn.complete(TURN_END as never)
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ type: 'Text', text: new RegExp(`${BURNING}:$`) })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /1 of 1 tool calls failed last turn/ })).toBeDefined()
      await ui.unmount()
    }
  })

  test(`${bar}: the character narrates the turn on a second line`, { options: { bar } }, async ($, on) => {
    const asked: string[] = []
    on('fs.read', () => ({ value: '# Someone\n\n- **Emoji:** 🧪\n- **Color:** #123456\n- **Speaks:** yes' }) as never)
    const clock = mock.clock(on)
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('model.complete', ($, e) => {
      if (isGist(e)) {
        return NO_GIST
      }
      asked.push(String(e.prompt))
      return { value: { isAnswered: true, text: '"Bug squashed, hooray!"', usage: USAGE } } as never
    })
    on('turn.complete', ($, e) => ({ text: e.answer }))
    await $.prompt.submit({ text: 'fix the login bug' } as never)
    await $.turn.complete(TURN_END as never)
    await clock.settle()
    expect(asked[0]).toContain('**Color:** #123456')
    expect(asked[0]).toContain('Last exchange:')
    expect(asked[0]).toContain('User: fix the login bug')
    expect(asked[0]).toContain('Assistant: Fixed the token check.')
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      const said = await ui.find({ type: 'Text', text: /Bug squashed, hooray!/ })
      const name = await ui.find({ type: 'Text', text: SAID })
      expect(said?.props.color).toBe('#123456')
      expect(name?.props.color).toBe('#123456')
      expect(await ui.find({ type: 'Text', text: /🧪/ })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: new RegExp(`${CALM}:$`) })).toBeDefined()
      await ui.unmount()
    }
  })

  test(`${bar}: the look comes from the bar's own profile files`, { options: { bar } }, async ($, on) => {
    const paths: string[] = []
    on('fs.read', ($, e) => {
      paths.push(String(e.path).replace(/\\/g, '/'))
      return { value: '# Someone\n\n- **Emoji:** 🦉\n- **Color:** #abcdef\n- **Speaks:** yes' } as never
    })
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      const line = await ui.find({ type: 'Text', text: new RegExp(`${CALM}:$`) })
      expect(line?.props.color).toBe('#abcdef')
      expect(String(line?.text)).toContain('🦉')
      await ui.unmount()
    }
    expect(paths.length).toBeGreaterThan(0)
    expect(paths.every(p => new RegExp(`/bars/${esc(bar)}/characters/[a-z0-9-]+\\.md$`).test(p))).toBe(true)
  })

  test(`${bar}: narration stays off when the setting is off`, { options: { bar, narrate: false } }, async ($, on) => {
    let calls = 0
    const clock = mock.clock(on)
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('model.complete', () => {
      calls += 1
      return { value: { isAnswered: true, text: 'nope', usage: USAGE } } as never
    })
    on('turn.complete', ($, e) => ({ text: e.answer }))
    await $.prompt.submit({ text: 'hi' } as never)
    await $.turn.complete(TURN_END as never)
    await clock.settle()
    expect(calls).toBe(0)
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ type: 'Text', text: new RegExp(`${CALM}:$`) })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: SAID })).toBeUndefined()
      await ui.unmount()
    }
  })

  test(`${bar}: /tovar-sidekick:narrate recaps the whole session in the character voice`, { options: { bar } }, async ($, on) => {
    const asked: string[] = []
    on('session.messages', () => ({
      value: [
        { role: 'user', text: 'fix the login bug', toolUses: [] },
        { role: 'assistant', text: 'Fixed the token check.', toolUses: [] },
      ],
    }) as never)
    on('model.complete', ($, e) => {
      asked.push(String(e.prompt))
      return { value: { isAnswered: true, text: 'What a session it was!', usage: USAGE } } as never
    })
    const ran = await $.command.run({ command: 'tovar-sidekick:narrate', args: '' } as never)
    expect(ran.text).toMatch(new RegExp(`${CALM}: What a session it was!$`))
    expect(asked[0]).toContain('Session so far:')
    expect(asked[0]).toContain('User: fix the login bug')
  })

  test(`${bar}: /tovar-sidekick:narrate with an empty session has nothing to say`, { options: { bar } }, async ($, on) => {
    let calls = 0
    on('session.messages', () => ({ value: [] }) as never)
    on('model.complete', () => {
      calls += 1
      return { value: { isAnswered: true, text: 'x', usage: USAGE } } as never
    })
    const ran = await $.command.run({ command: 'tovar-sidekick:narrate', args: '' } as never)
    expect(ran.text).toMatch(new RegExp(`${CALM} has nothing to narrate yet\\.$`))
    expect(calls).toBe(0)
  })

  test(`${bar}: state saved by an older version never shows "undefined"`, { options: { bar } }, async ($, on) => {
    const old = { mood: 'calm', tools: 3, failures: 0, seconds: 12 }
    on('state.get', () => ({ value: { value: old, version: 1 } }) as never)
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ type: 'Text', text: /undefined/ })).toBeUndefined()
      expect(await ui.find({ type: 'Text', text: /last turn 12s, 3 tool calls/ })).toBeDefined()
      await ui.unmount()
    }
  })

  test(`${bar}: state saved by another bar never leaks in`, { options: { bar } }, async ($, on) => {
    const other = {
      bar: 'some-other-bar',
      mood: 'calm',
      pick: 99,
      decks: { calm: [99], working: [], burning: [] },
      last: { calm: 99, working: -1, burning: -1 },
      narration: 'A line from another bar.',
    }
    on('state.get', () => ({ value: { value: other, version: 1 } }) as never)
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ type: 'Text', text: new RegExp(`${CALM}:$`) })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /undefined/ })).toBeUndefined()
      expect(await ui.find({ type: 'Text', text: /another bar/ })).toBeUndefined()
      await ui.unmount()
    }
  })

  // Each session start reads `opening` (fresh state, or state another bar
  // left behind), then the bar reads back what the plugin wrote.
  const startsFrom = async ($: Parameters<TestBody>[0], on: Parameters<TestBody>[1], opening: () => unknown): Promise<string[]> => {
    let stored: unknown
    let version = 0
    on('state.get', () => ({ value: { value: stored, version } }) as never)
    on('state.set', ($, e) => {
      stored = (e as { value: unknown }).value
      version += 1
      return { value: { isSet: true, version } } as never
    })
    on('session.start', ($, e) => ({ cwd: e.cwd }))
    on('command.register', ($, e) => ({ value: { command: e.name } }) as never)
    const firsts: string[] = []
    for (let i = 0; i < 20; i += 1) {
      stored = opening()
      await $.session.start(SESSION as never)
      const names: string[] = []
      for (const surface of SURFACES) {
        const ui = await $.ui.mount(band(surface))
        const line = await ui.find({ type: 'Text', text: new RegExp(`${CALM}:$`) })
        expect(line).toBeDefined()
        names.push(String(line?.text).replace(/^\S+ /, '').replace(/:$/, ''))
        await ui.unmount()
      }
      expect(names[1]).toBe(names[0])
      firsts.push(names[0] ?? '')
    }
    return firsts
  }

  test(`${bar}: a new session starts on a random character`, { options: { bar } }, async ($, on) => {
    const firsts = await startsFrom($, on, () => ({ bar }))
    // A roster with one idle character has nothing to randomize.
    if (CALM_SIZE > 1) {
      expect(new Set(firsts).size).toBeGreaterThan(1)
    } else {
      expect(new Set(firsts).size).toBe(1)
    }
  })

  test(`${bar}: switching bars mid-session opens on a random character of the new bar`, { options: { bar } }, async ($, on) => {
    const finished = {
      bar: 'some-other-bar',
      mood: 'calm',
      tools: 2,
      failures: 0,
      seconds: 12,
      pick: 3,
      decks: { calm: [1, 2], working: [], burning: [] },
      last: { calm: 3, working: -1, burning: -1 },
      scene: 5,
      narration: null,
    }
    const firsts = await startsFrom($, on, () => structuredClone(finished))
    if (CALM_SIZE > 1) {
      expect(new Set(firsts).size).toBeGreaterThan(1)
    }
  })

  test(`${bar}: the same character stays through every state`, { options: { bar, narrate: false } }, async ($, on) => {
    mock.clock(on)
    let isError = false
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('tool.call', () => ({ result: 'x', isError }) as never)
    on('turn.complete', ($, e) => ({ text: e.answer }))
    const seen: string[] = []
    const look = async () => {
      const ui = await $.ui.mount(band('terminal'))
      seen.push(String((await ui.find({ type: 'Text', text: TITLE }))?.text))
      await ui.unmount()
    }
    for (const failing of [false, true, false]) {
      isError = failing
      await $.prompt.submit({ text: 'task' } as never)
      await look()
      await $.tool.call({ tool: 'Bash', command: 'x', tool_use_id: `u${seen.length}` } as never)
      await $.turn.complete(TURN_END as never)
      await look()
    }
    expect(new Set(seen).size).toBe(1)
  })

  test(`${bar}: the character greets at the start of a session, once`, { options: { bar } }, async ($, on) => {
    const rules: string[] = []
    const clock = mock.clock(on)
    on('session.start', ($, e) => ({ cwd: e.cwd }))
    on('command.register', ($, e) => ({ value: { command: e.name } }) as never)
    on('model.complete', ($, e) => {
      rules.push(String(e.system))
      return { value: { isAnswered: true, text: 'Hello there.', usage: USAGE } } as never
    })
    await $.session.start(SESSION as never)
    await clock.settle()
    await $.session.start(SESSION as never)
    await clock.settle()
    expect(rules.length).toBe(1)
    expect(rules[0]).toContain('session is just starting')
    const ui = await $.ui.mount(band('terminal'))
    expect(await ui.find({ type: 'Text', text: /Hello there\./ })).toBeDefined()
    await ui.unmount()
  })

  test(`${bar}: no greeting costs a model call in a headless session`, { options: { bar } }, async ($, on) => {
    let calls = 0
    const clock = mock.clock(on)
    on('session.start', ($, e) => ({ cwd: e.cwd }))
    on('command.register', ($, e) => ({ value: { command: e.name } }) as never)
    on('model.complete', () => {
      calls += 1
      return { value: { isAnswered: true, text: 'Hello.', usage: USAGE } } as never
    })
    await $.session.start({ ...SESSION, isInteractive: false } as never)
    await clock.settle()
    expect(calls).toBe(0)
  })

  test(`${bar}: the character says goodbye with the line from their profile`, { options: { bar } }, async ($, on) => {
    const said: string[] = []
    on('fs.read', () => ({ value: '# Someone\n\n- **Emoji:** 👊\n\n## Goodbye\nSo long, friend.\n' }) as never)
    on('ui.log', ($, e) => {
      said.push(String((e as { text?: unknown }).text))
      return { value: undefined } as never
    })
    on('session.end', ($, e) => ({ sessionId: e.sessionId }) as never)
    await $.session.end({ reason: 'prompt_input_exit', sessionId: 's1', resume: { id: 's1' } } as never)
    expect(said.join(' ')).toContain('So long, friend.')
    expect(said.join(' ')).toMatch(new RegExp(ANY))
  })

  test(`${bar}: each running helper has its own character`, { options: { bar, narrate: false } }, async ($, on) => {
    mock.clock(on)
    const described: string[] = []
    let n = 0
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('agent.spawn', ($, e) => {
      described.push(e.description)
      n += 1
      return { model: 'haiku', agentId: `a${n}` }
    })
    on('turn.complete', ($, e) => ({ text: e.answer }))
    await $.prompt.submit({ text: 'go' } as never)
    const lines = async () => {
      const ui = await $.ui.mount(band('terminal'))
      const found = await ui.findAll({ type: 'Text', text: /I'm / })
      await ui.unmount()
      return found.map(t => String(t.text))
    }
    const titled = await $.ui.mount(band('terminal'))
    const main = String((await titled.find({ type: 'Text', text: TITLE }))?.text)
    await titled.unmount()
    for (const id of ['t1', 't2']) {
      await $.agent.spawn({ tool_use_id: id, prompt: 'p', description: 'Set name', subagentType: 'general-purpose' } as never)
    }
    expect(new Set(described).size).toBe(Math.min(2, EVERYONE.length - 1))
    for (const name of described) {
      expect(EVERYONE.map(c => c.name)).toContain(name)
      expect(main.endsWith(` ${name}:`)).toBe(false)
    }
    expect((await lines()).length).toBe(3)
    await $.turn.complete({ ...TURN_END, agentId: 'a1' } as never)
    expect((await lines()).length).toBe(2)
    await $.turn.complete({ ...TURN_END, agentId: 'a2' } as never)
    expect((await lines()).length).toBe(1)
  })

  test(`${bar}: a refused helper leaves no line behind`, { options: { bar, narrate: false } }, async ($, on) => {
    on('agent.spawn', () => ({ deny: 'no' }))
    await $.agent.spawn({ tool_use_id: 't1', prompt: 'p', description: 'x', subagentType: 'general-purpose' } as never).catch(() => undefined)
    const ui = await $.ui.mount(band('terminal'))
    expect((await ui.findAll({ type: 'Text', text: /I'm / })).length).toBe(1)
    await ui.unmount()
  })

  test(`${bar}: a helper's row is labelled with the character`, { options: { bar } }, async ($, on) => {
    const name = EVERYONE[0]!.name
    on('fs.read', () => ({ value: '# Someone\n\n- **Emoji:** 🧪\n' }) as never)
    on('ui.render', ($, e) => {
      const { Text } = $.ui.resolve(e)
      return <Text>{String((e.props as { label?: string }).label)}</Text>
    })
    const ui = await $.ui.mount({
      plugin: 'tovar-sidekick', surface: 'terminal', component: 'AgentRow',
      props: { id: 'a1', description: name, rowIds: ['a1'], isHidden: false } as never,
    })
    expect(await ui.find({ type: 'Text', text: new RegExp(`^🧪 ${esc(name)}$`) })).toBeDefined()
    await ui.unmount()
  })

  test(`${bar}: the character says what they are doing, from their own side`, { options: { bar, narrate: false } }, async ($, on) => {
    mock.clock(on)
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('tool.call', () => ({ result: 'x', isError: true }) as never)
    on('turn.complete', ($, e) => ({ text: e.answer }))
    const line = async () => {
      const ui = await $.ui.mount(band('terminal'))
      expect(await ui.find({ type: 'Text', text: TITLE })).toBeDefined()
      const text = String((await ui.find({ type: 'Text', text: THINKING }))?.text)
      await ui.unmount()
      return text
    }
    expect(await line()).toMatch(/until you give me a task$/)
    await $.prompt.submit({ text: 'go' } as never)
    expect(await line()).toMatch(/while the work gets done$/)
    await $.turn.complete(TURN_END as never)
    expect(await line()).toMatch(/before I fill you in$/)
    await $.prompt.submit({ text: 'again' } as never)
    await $.tool.call({ tool: 'Bash', command: 'x', tool_use_id: 'u1' } as never)
    await $.turn.complete(TURN_END as never)
    expect(await line()).toMatch(/while I size up this mess$/)
  })

  test(`${bar}: silent characters make sounds, then think the summary on the next line`, { options: { bar } }, async ($, on) => {
    const rules: string[] = []
    const clock = mock.clock(on)
    on('fs.read', () => ({ value: '# Someone\n\n- **Emoji:** 🗡️\n- **Color:** #2e9e44\n- **Speaks:** NO. Out loud, sounds only.' }) as never)
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('model.complete', ($, e) => {
      rules.push(String(e.system))
      return { value: { isAnswered: true, text: '"Hup! Hyaah!"\n\nThe login bug is fixed.\nThe tests pass.', usage: USAGE } } as never
    })
    on('turn.complete', ($, e) => ({ text: e.answer }))
    await $.prompt.submit({ text: 'fix it' } as never)
    await $.turn.complete(TURN_END as never)
    await clock.settle()
    expect(rules[0]).toContain('Second line: their thoughts')
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      const said = await ui.find({ type: 'Text', text: /^- Hup! Hyaah!$/ })
      const thought = await ui.find({ type: 'Text', text: /^The login bug is fixed\. The tests pass\.$/ })
      expect(said?.props.color).toBe('#2e9e44')
      expect(thought?.props.color).toBe('#2e9e44')
      await ui.unmount()
    }
  })

  test(`${bar}: a speaking character always gets one quoted paragraph`, { options: { bar } }, async ($, on) => {
    const clock = mock.clock(on)
    on('fs.read', () => ({ value: '# Someone\n\n- **Emoji:** 👊\n- **Color:** #3a6fd6\n- **Speaks:** yes' }) as never)
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('model.complete', () => ({ value: { isAnswered: true, text: 'Show me your moves!\nThe tests pass!', usage: USAGE } }) as never)
    on('turn.complete', ($, e) => ({ text: e.answer }))
    await $.prompt.submit({ text: 'fix it' } as never)
    await $.turn.complete(TURN_END as never)
    await clock.settle()
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ type: 'Text', text: /^- Show me your moves! The tests pass!$/ })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /^The tests pass/ })).toBeUndefined()
      await ui.unmount()
    }
  })

  test(`${bar}: the character thinking is the one who gives the summary`, { options: { bar } }, async ($, on) => {
    const clock = mock.clock(on)
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('model.complete', async () => {
      await clock.sleep(3000)
      return { value: { isAnswered: true, text: 'All done here.', usage: USAGE } } as never
    })
    on('turn.complete', ($, e) => ({ text: e.answer }))
    await $.prompt.submit({ text: 'fix it' } as never)
    await $.turn.complete(TURN_END as never)
    const thinkers: string[] = []
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      const line = await ui.find({ type: 'Text', text: new RegExp(`${CALM}:$`) })
      thinkers.push(String(line?.text))
      expect(await ui.find({ type: 'Text', text: SAID })).toBeUndefined()
      expect(await ui.find({ type: 'Text', text: /last turn \d+s, 0 tool calls/ })).toBeDefined()
      await ui.unmount()
    }
    await clock.advance(3000)
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      const speaking = String((await ui.find({ type: 'Text', text: TITLE }))?.text)
      expect(await ui.find({ type: 'Text', text: /All done here\./ })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: THINKING })).toBeUndefined()
      expect(speaking).toBe(thinkers[0])
      await ui.unmount()
    }
    expect(thinkers[1]).toBe(thinkers[0])
  })

  test(`${bar}: a helper agent finishing changes nothing on the bar`, { options: { bar } }, async ($, on) => {
    let calls = 0
    const clock = mock.clock(on)
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('model.complete', ($, e) => {
      if (isGist(e)) {
        return NO_GIST
      }
      calls += 1
      return { value: { isAnswered: true, text: 'Too early.', usage: USAGE } } as never
    })
    on('turn.complete', ($, e) => ({ text: e.answer }))
    await $.prompt.submit({ text: 'fix it' } as never)
    const before: string[] = []
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      before.push(String((await ui.find({ type: 'Text', text: THINKING }))?.text))
      await ui.unmount()
    }
    await $.turn.complete({ ...TURN_END, agentId: 'helper-1' } as never)
    await clock.settle()
    for (const [i, surface] of SURFACES.entries()) {
      const ui = await $.ui.mount(band(surface))
      expect(String((await ui.find({ type: 'Text', text: THINKING }))?.text)).toBe(before[i])
      expect(await ui.find({ type: 'Text', text: new RegExp(`${WORKING}:$`) })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /tool calls so far/ })).toBeDefined()
      await ui.unmount()
    }
    expect(calls).toBe(0)
  })

  test(`${bar}: a late narration never lands under a newer character`, { options: { bar } }, async ($, on) => {
    const clock = mock.clock(on)
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('model.complete', async ($, e) => {
      if (isGist(e)) {
        return NO_GIST
      }
      await clock.sleep(3000)
      return { value: { isAnswered: true, text: 'Old news.', usage: USAGE } } as never
    })
    on('turn.complete', ($, e) => ({ text: e.answer }))
    await $.prompt.submit({ text: 'first' } as never)
    await $.turn.complete(TURN_END as never)
    await $.prompt.submit({ text: 'second' } as never)
    await clock.advance(3000)
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ type: 'Text', text: /Old news/ })).toBeUndefined()
      expect(await ui.find({ type: 'Text', text: new RegExp(`${WORKING}:$`) })).toBeDefined()
      await ui.unmount()
    }
  })
  test(`${bar}: a model that gives no answer keeps the facts line`, { options: { bar } }, async ($, on) => {
    const clock = mock.clock(on)
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('model.complete', () => ({
      value: { isAnswered: false, reason: 'api-error', status: 529, error: 'overloaded', usage: USAGE },
    }) as never)
    on('turn.complete', ($, e) => ({ text: e.answer }))
    await $.prompt.submit({ text: 'fix it' } as never)
    await $.turn.complete(TURN_END as never)
    await clock.settle()
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ type: 'Text', text: new RegExp(`${CALM}:$`) })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /last turn \d+s, 0 tool calls/ })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: SAID })).toBeUndefined()
      expect(await ui.find({ type: 'Text', text: /undefined|null/ })).toBeUndefined()
      await ui.unmount()
    }
  })

  test(`${bar}: a model call that fails outright keeps the facts line and the turn`, { options: { bar } }, async ($, on) => {
    const clock = mock.clock(on)
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('model.complete', () => ({ deny: 'no network in this test' }))
    on('turn.complete', ($, e) => ({ text: e.answer }))
    await $.prompt.submit({ text: 'fix it' } as never)
    const done = await $.turn.complete(TURN_END as never)
    await clock.settle()
    expect((done as { text?: string }).text).toBe(TURN_END.answer)
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ type: 'Text', text: /last turn \d+s, 0 tool calls/ })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: SAID })).toBeUndefined()
      expect(await ui.find({ type: 'Text', text: /undefined|null/ })).toBeUndefined()
      await ui.unmount()
    }
  })

  test(`${bar}: an empty or quotes-only answer keeps the facts line`, { options: { bar } }, async ($, on) => {
    const clock = mock.clock(on)
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('model.complete', () => ({ value: { isAnswered: true, text: ' "" ', usage: USAGE } }) as never)
    on('turn.complete', ($, e) => ({ text: e.answer }))
    await $.prompt.submit({ text: 'fix it' } as never)
    await $.turn.complete(TURN_END as never)
    await clock.settle()
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ type: 'Text', text: /last turn \d+s, 0 tool calls/ })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: SAID })).toBeUndefined()
      expect(await ui.find({ type: 'Text', text: /^- $/ })).toBeUndefined()
      await ui.unmount()
    }
  })

  test(`${bar}: a missing profile file falls back to the default emoji and mood color`, { options: { bar } }, async ($, on) => {
    const asked: string[] = []
    const clock = mock.clock(on)
    on('fs.read', () => ({ deny: 'no such file' }))
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('model.complete', ($, e) => {
      asked.push(String(e.prompt))
      return { value: { isAnswered: true, text: 'Done.', usage: USAGE } } as never
    })
    on('turn.complete', ($, e) => ({ text: e.answer }))
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      const line = await ui.find({ type: 'Text', text: new RegExp(`${CALM}:$`) })
      expect(String(line?.text)).toMatch(/^🎮 /)
      expect(line?.props.color).toBe('#5fb4ff')
      await ui.unmount()
    }
    await $.prompt.submit({ text: 'fix it' } as never)
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      const line = await ui.find({ type: 'Text', text: new RegExp(`${WORKING}:$`) })
      expect(line?.props.color).toBe('#f8d030')
      await ui.unmount()
    }
    await $.turn.complete(TURN_END as never)
    await clock.settle()
    expect(asked[0]).toMatch(new RegExp(`Character profile:\\n# ${CALM}\\n`))
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ type: 'Text', text: /^- Done\.$/ })).toBeDefined()
      await ui.unmount()
    }
  })

  test(`${bar}: a very long narration is clipped`, { options: { bar } }, async ($, on) => {
    const clock = mock.clock(on)
    on('fs.read', () => ({ value: '# Someone\n\n- **Emoji:** 👊\n- **Color:** #3a6fd6\n- **Speaks:** yes' }) as never)
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('model.complete', () => ({ value: { isAnswered: true, text: 'word '.repeat(300), usage: USAGE } }) as never)
    on('turn.complete', ($, e) => ({ text: e.answer }))
    await $.prompt.submit({ text: 'fix it' } as never)
    await $.turn.complete(TURN_END as never)
    await clock.settle()
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      const said = String((await ui.find({ type: 'Text', text: /^- word/ }))?.text)
      expect(said.endsWith('…')).toBe(true)
      expect(said.length).toBe(362)
      await ui.unmount()
    }
  })

  test(`${bar}: markdown and wrapping quotes from the model are tidied away`, { options: { bar } }, async ($, on) => {
    const clock = mock.clock(on)
    on('fs.read', () => ({ value: '# Someone\n\n- **Emoji:** 👊\n- **Color:** #3a6fd6\n- **Speaks:** yes' }) as never)
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('model.complete', () => ({
      value: { isAnswered: true, text: '“**Wahoo!** The `login` bug\n- is _fixed_, and *all* tests pass.”', usage: USAGE },
    }) as never)
    on('turn.complete', ($, e) => ({ text: e.answer }))
    await $.prompt.submit({ text: 'fix it' } as never)
    await $.turn.complete(TURN_END as never)
    await clock.settle()
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ type: 'Text', text: /^- Wahoo! The login bug is fixed, and all tests pass\.$/ })).toBeDefined()
      await ui.unmount()
    }
  })

  test(`${bar}: the bar steps aside while a survey shows`, { options: { bar } }, async ($, on) => {
    on('ui.render', ($, e) => {
      const { Box } = $.ui.resolve(e)
      return <Box />
    })
    for (const surface of SURFACES) {
      const target = band(surface) as { props: Record<string, unknown> }
      const ui = await $.ui.mount({ ...band(surface), props: { ...target.props, hasSurvey: true } } as never)
      expect(await ui.find({ type: 'Text', text: /^- / })).toBeUndefined()
      expect(await ui.find({ type: 'Text', text: /first prompt/ })).toBeUndefined()
      await ui.unmount()
    }
  })

  test(`${bar}: a denied tool call counts as a call, not a failure`, { options: { bar, narrate: false } }, async ($, on) => {
    mock.clock(on)
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('tool.call', () => ({ deny: 'not allowed' }))
    on('turn.complete', ($, e) => ({ text: e.answer }))
    await $.prompt.submit({ text: 'run it' } as never)
    try {
      await $.tool.call({ tool: 'Bash', command: 'rm -rf /', tool_use_id: 'u1' } as never)
    } catch {
      // denied on purpose
    }
    await $.turn.complete(TURN_END as never)
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ type: 'Text', text: new RegExp(`${CALM}:$`) })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /failed/ })).toBeUndefined()
      expect(await ui.find({ type: 'Text', text: /^last turn \d+s, 1 tool calls$/ })).toBeDefined()
      await ui.unmount()
    }
  })

  test(`${bar}: a session start registers no command: the skills name them`, { options: { bar } }, async ($, on) => {
    const names: string[] = []
    on('session.start', ($, e) => ({ cwd: e.cwd }))
    on('command.register', ($, e) => {
      names.push(e.name)
      return { value: { command: e.name } } as never
    })
    await $.session.start(SESSION as never)
    expect(names).toEqual([])
  })

  test(`${bar}: a command that prints output gets a summary`, { options: { bar } }, async ($, on) => {
    const asked: string[] = []
    const clock = mock.clock(on)
    on('command.run', () => ({ text: 'Compacted (ctrl+o to see full summary)' }))
    on('model.complete', ($, e) => {
      asked.push(String(e.prompt))
      return { value: { isAnswered: true, text: 'All tidy now.', usage: USAGE } } as never
    })
    await $.command.run({ command: 'compact', args: '' } as never)
    await clock.settle()
    expect(asked[0]).toContain('User ran: /compact')
    expect(asked[0]).toContain('Compacted (ctrl+o to see full summary)')
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ type: 'Text', text: new RegExp(`${CALM}:$`) })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /All tidy now\./ })).toBeDefined()
      await ui.unmount()
    }
  })

  test(`${bar}: the facts line names the command that ran`, { options: { bar, narrate: false } }, async ($, on) => {
    let calls = 0
    on('command.run', () => ({ text: 'Compacted' }))
    on('model.complete', () => {
      calls += 1
      return { value: { isAnswered: true, text: 'x', usage: USAGE } } as never
    })
    await $.command.run({ command: 'compact', args: '' } as never)
    expect(calls).toBe(0)
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(band(surface))
      expect(await ui.find({ type: 'Text', text: new RegExp(`${CALM}:$`) })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /ran \/compact/ })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /first prompt/ })).toBeUndefined()
      await ui.unmount()
    }
  })

  test(`${bar}: a command that shows no text changes nothing`, { options: { bar } }, async ($, on) => {
    let calls = 0
    const clock = mock.clock(on)
    on('command.run', () => ({}))
    on('model.complete', () => {
      calls += 1
      return { value: { isAnswered: true, text: 'x', usage: USAGE } } as never
    })
    await $.command.run({ command: 'config', args: '' } as never)
    await clock.settle()
    expect(calls).toBe(0)
    const ui = await $.ui.mount(band('terminal'))
    expect(await ui.find({ type: 'Text', text: /waiting for your first prompt/ })).toBeDefined()
    await ui.unmount()
  })

  test(`${bar}: typing a command never brings on a working character by itself`, { options: { bar } }, async ($, on) => {
    on('prompt.submit', ($, e) => ({ text: e.text }))
    await $.prompt.submit({ text: '/compact', command: { name: 'compact', args: '' } } as never)
    const ui = await $.ui.mount(band('terminal'))
    expect(await ui.find({ type: 'Text', text: new RegExp(`${CALM}:$`) })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /tool calls so far/ })).toBeUndefined()
    await ui.unmount()
  })

  test(`${bar}: a command that asks the model shows a working character`, { options: { bar } }, async ($, on) => {
    mock.clock(on)
    on('prompt.submit', ($, e) => ({ text: e.text }))
    on('turn.start', ($, e) => ({ turnId: e.turnId }))
    await $.prompt.submit({ text: '/review', command: { name: 'review', args: '' } } as never)
    await $.turn.start({ text: '', turnId: 't1' } as never)
    const ui = await $.ui.mount(band('terminal'))
    expect(await ui.find({ type: 'Text', text: new RegExp(`${WORKING}:$`) })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /0 tool calls so far/ })).toBeDefined()
    await ui.unmount()
  })

  const QUESTIONS = [
    {
      question: 'Which database should we use?',
      header: 'Database',
      multiSelect: false,
      options: [
        { label: 'Postgres (Recommended)', description: 'Solid and well known.' },
        { label: 'SQLite', description: 'One file, no server.' },
      ],
    },
  ]
  const dialog = (surface: (typeof SURFACES)[number], questions: unknown[] = QUESTIONS) => ({
    plugin: 'tovar-sidekick',
    surface,
    component: 'AskUserQuestion' as const,
    props: { tool: 'AskUserQuestion', questions } as never,
  })
  // Stands for the engine's own dialog beneath the plugin.
  const engineDialog = (on: Parameters<TestBody>[1]) => on('ui.render', () => ({ type: 'engine', ref: 0 }) as never)
  // Nothing of the plugin's around the dialog: the engine's own is drawn.
  const leftAlone = async ($: Parameters<TestBody>[0], surface: (typeof SURFACES)[number]): Promise<void> => {
    let error = ''
    try {
      const ui = await $.ui.mount(dialog(surface))
      error = String(await ui.find({ type: 'Text', text: /^- / }))
      await ui.unmount()
    } catch (e) {
      error = String(e)
    }
    expect(error).toMatch(/drew nothing|undefined/)
  }

  test(`${bar}: the character reasons about the recommended option above a question`, { options: { bar } }, async ($, on) => {
    const asked: string[] = []
    const clock = mock.clock(on)
    engineDialog(on)
    const held = openCall(on)
    on('model.complete', ($, e) => {
      asked.push(String(e.prompt))
      return { value: { isAnswered: true, text: 'Postgres, a sturdy pick!', usage: USAGE } } as never
    })
    const call = $.tool.call({ tool: 'AskUserQuestion', questions: QUESTIONS, tool_use_id: 'q1' } as never)
    await until(() => asked.length > 0)
    await clock.settle()
    expect(asked[0]).toContain('Question: Which database should we use?')
    expect(asked[0]).toContain('Postgres (Recommended)')
    expect(asked[0]).toContain('One option is recommended')
    for (const surface of SURFACES) {
      const ui = await $.ui.mount(dialog(surface))
      expect(await ui.find({ type: 'Text', text: new RegExp(`${WORKING}:$|${CALM}:$`) })).toBeDefined()
      expect(await findSoon(() => ui.find({ type: 'Text', text: /Postgres, a sturdy pick!/ }))).toBeDefined()
      await ui.unmount()
    }
    held.answer()
    await call
    await leftAlone($, 'terminal')
  })

  test(`${bar}: with no recommended option the character says a line for the moment`, { options: { bar } }, async ($, on) => {
    const asked: string[] = []
    const clock = mock.clock(on)
    engineDialog(on)
    const held = openCall(on)
    on('model.complete', ($, e) => {
      asked.push(String(e.prompt))
      return { value: { isAnswered: true, text: 'Choose wisely.', usage: USAGE } } as never
    })
    const open = QUESTIONS.map(q => ({ ...q, options: q.options.map(o => ({ ...o, label: o.label.replace(' (Recommended)', '') })) }))
    const call = $.tool.call({ tool: 'AskUserQuestion', questions: open, tool_use_id: 'q2' } as never)
    await until(() => asked.length > 0)
    await clock.settle()
    expect(asked[0]).toContain('No option is recommended')
    const ui = await $.ui.mount(dialog('terminal', open))
    expect(await findSoon(() => ui.find({ type: 'Text', text: /Choose wisely\./ }))).toBeDefined()
    await ui.unmount()
    held.answer()
    await call
  })

  test(`${bar}: the character reads the question until their take arrives`, { options: { bar } }, async ($, on) => {
    mock.clock(on)
    engineDialog(on)
    const held = openCall(on)
    let calls = 0
    on('model.complete', () => {
      calls += 1
      return new Promise(() => undefined)
    })
    const call = $.tool.call({ tool: 'AskUserQuestion', questions: QUESTIONS, tool_use_id: 'q3' } as never)
    await until(() => calls > 0)
    const ui = await $.ui.mount(dialog('terminal'))
    expect(await ui.find({ type: 'Text', text: / I'm reading your question/ })).toBeDefined()
    await ui.unmount()
    held.answer()
    await call
  })

  test(`${bar}: with Narrate off the question dialog is left alone`, { options: { bar, narrate: false } }, async ($, on) => {
    let calls = 0
    const clock = mock.clock(on)
    engineDialog(on)
    const held = openCall(on)
    on('model.complete', () => {
      calls += 1
      return { value: { isAnswered: true, text: 'x', usage: USAGE } } as never
    })
    const call = $.tool.call({ tool: 'AskUserQuestion', questions: QUESTIONS, tool_use_id: 'q4' } as never)
    await new Promise(done => setTimeout(done, 50))
    await clock.settle()
    expect(calls).toBe(0)
    await leftAlone($, 'terminal')
    held.answer()
    await call
  })

  test(`${bar}: /tovar-sidekick:narrate says so when the model gives no answer`, { options: { bar } }, async ($, on) => {
    on('session.messages', () => ({ value: [{ role: 'user', text: 'fix the login bug', toolUses: [] }] }) as never)
    on('model.complete', () => ({ value: { isAnswered: false, reason: 'aborted', usage: USAGE } }) as never)
    const ran = await $.command.run({ command: 'tovar-sidekick:narrate', args: '' } as never)
    expect(ran.text).toMatch(new RegExp(`${CALM} lost their voice\\. Try again\\.$`))
    expect(ran.text).not.toMatch(/undefined|null/)
  })

  test(`${bar}: /tovar-sidekick:narrate says so when the model call fails outright`, { options: { bar } }, async ($, on) => {
    on('session.messages', () => ({ value: [{ role: 'user', text: 'fix the login bug', toolUses: [] }] }) as never)
    on('model.complete', () => ({ deny: 'no network in this test' }))
    const ran = await $.command.run({ command: 'tovar-sidekick:narrate', args: '' } as never)
    expect(ran.text).toMatch(new RegExp(`${CALM} lost their voice\\. Try again\\.$`))
  })

  test(`${bar}: /tovar-sidekick:narrate gives a silent character sounds, then thoughts`, { options: { bar } }, async ($, on) => {
    on('fs.read', () => ({ value: '# Someone\n\n- **Emoji:** 🗡️\n- **Color:** #2e9e44\n- **Speaks:** NO. Sounds only.' }) as never)
    on('session.messages', () => ({ value: [{ role: 'user', text: 'fix the login bug', toolUses: [] }] }) as never)
    on('model.complete', () => ({ value: { isAnswered: true, text: 'Hup! Hyaah!\nThe bug is gone.\nAll green.', usage: USAGE } }) as never)
    const ran = await $.command.run({ command: 'tovar-sidekick:narrate', args: '' } as never)
    expect(ran.text).toMatch(new RegExp(`^🗡️ ${CALM}: “Hup! Hyaah!”\\nThe bug is gone\\. All green\\.$`))
  })

  test(`${bar}: /tovar-sidekick:narrate still recaps when Narrate is off`, { options: { bar, narrate: false } }, async ($, on) => {
    on('session.messages', () => ({ value: [{ role: 'user', text: 'fix the login bug', toolUses: [] }] }) as never)
    on('model.complete', () => ({ value: { isAnswered: true, text: 'A fine session.', usage: USAGE } }) as never)
    const ran = await $.command.run({ command: 'tovar-sidekick:narrate', args: '' } as never)
    expect(ran.text).toMatch(new RegExp(`${CALM}: A fine session\\.$`))
  })
}

test('the character sits in its own box', async $ => {
  for (const surface of SURFACES) {
    const ui = await $.ui.mount(band(surface))
    const boxes = await ui.findAll({ type: 'Box' })
    expect(boxes.filter((b: any) => b.props.borderStyle === 'round').length).toBe(1)
    await ui.unmount()
  }
})


const SETTINGS = '{"format": 1, "spinner": {"set": "sitcoms"}}'

const AUTO: { title: string; env: Record<string, string>; path: string }[] = [
  { title: 'the config folder', env: { CLAUDE_CONFIG_DIR: '/conf', HOME: '/home/me' }, path: '/conf/tovar-customize/settings.json' },
  { title: 'the home folder', env: { HOME: '/home/me' }, path: '/home/me/.claude/tovar-customize/settings.json' },
  { title: 'the Windows profile folder', env: { USERPROFILE: '/users/me' }, path: '/users/me/.claude/tovar-customize/settings.json' },
  { title: 'the old customize folder', env: { HOME: '/home/me' }, path: '/home/me/.claude/customize/settings.json' },
]

for (const { title, env, path } of AUTO) {
  test(`auto follows the active set found under ${title}`, { options: { bar: 'auto' } }, async ($, on) => {
    on('env.get', ($, e) => ({ value: env[e.name] }) as never)
    on('fs.read', ($, e) => (String(e.path).replace(/\\/g, '/').endsWith(path) ? { value: SETTINGS } : { deny: 'no such file' }) as never)
    const calm = BARS['sitcoms']!.calm.map(c => esc(c.name)).join('|')
    const ui = await $.ui.mount(band('terminal'))
    expect(await ui.find({ type: 'Text', text: new RegExp(`(${calm}):$`) })).toBeDefined()
    await ui.unmount()
  })
}

test('auto with no active set shows smash-bros', { options: { bar: 'auto' } }, async ($, on) => {
  on('env.get', () => ({ value: '/home/me' }) as never)
  on('fs.read', () => ({ deny: 'no such file' }))
  const calm = BARS['smash-bros']!.calm.map(c => esc(c.name)).join('|')
  const ui = await $.ui.mount(band('terminal'))
  expect(await ui.find({ type: 'Text', text: new RegExp(`(${calm}):$`) })).toBeDefined()
  await ui.unmount()
})

test('a fixed Bar value wins over the active set', { options: { bar: 'legendary-birds' } }, async ($, on) => {
  on('env.get', () => ({ value: '/home/me' }) as never)
  on('fs.read', () => ({ value: SETTINGS }) as never)
  const calm = BARS['legendary-birds']!.calm.map(c => esc(c.name)).join('|')
  const ui = await $.ui.mount(band('terminal'))
  expect(await ui.find({ type: 'Text', text: new RegExp(`(${calm}):$`) })).toBeDefined()
  await ui.unmount()
})

// Last in the file: its session start leaves calls running that would reach
// the model of a later test.
test(`while working, the character sums up the request in one sentence`, { options: { bar: 'sitcoms' } }, async ($, on) => {
  const asked: string[] = []
  const clock = mock.clock(on)
  on('prompt.submit', ($, e) => ({ text: e.text }))
  on('model.complete', ($, e) => {
    if (!isGist(e)) {
      return NO_GIST
    }
    asked.push(String(e.prompt))
    return { value: { isAnswered: true, text: '"Time to fix that login bug!"', usage: USAGE } } as never
  })
  on('turn.complete', ($, e) => ({ text: e.answer }))
  on('command.register', ($, e) => ({ value: { command: e.name } }) as never)
  on('session.start', ($, e) => ({ cwd: e.cwd }))
  await $.session.start(SESSION as never)
  await $.prompt.submit({ text: 'fix the login bug' } as never)
  await clock.settle()
  expect(asked[0]).toContain('fix the login bug')
  for (const surface of SURFACES) {
    const ui = await $.ui.mount(band(surface))
    expect(await ui.find({ type: 'Text', text: /- \(?Time to fix that login bug!\)?$/ })).toBeDefined()
    await ui.unmount()
  }
  await $.turn.complete(TURN_END as never)
  await clock.settle()
  for (const surface of SURFACES) {
    const ui = await $.ui.mount(band(surface))
    expect(await ui.find({ type: 'Text', text: /Time to fix that login bug/ })).toBeUndefined()
    await ui.unmount()
  }
})

// /tovar-sidekick:pick, on the sitcoms bar.
const PICK = { bar: 'sitcoms', narrate: false }
const pane = (surface: (typeof SURFACES)[number]) => ({
  plugin: 'tovar-sidekick',
  surface,
  component: 'Pane' as const,
  requestId: 'sidekick-pick',
  props: { title: 'Pick a character', isFocused: true, bodyColumns: 60, placement: 'dock' } as never,
})
const shows = async ($: Parameters<TestBody>[0], name: string): Promise<boolean> => {
  const ui = await $.ui.mount(band('terminal'))
  const found = await ui.find({ type: 'Text', text: new RegExp(`${esc(name)}:$`) })
  await ui.unmount()
  return found !== undefined
}

// The engine reads no real files in tests: each profile names its series.
const SITCOM_SERIES: Record<string, string> = {
  chandler: 'Friends', monica: 'Friends', phoebe: 'Friends', ross: 'Friends',
  'jerry-seinfeld': 'Seinfeld', kramer: 'Seinfeld', 'george-costanza': 'Seinfeld',
  rick: 'Rick and Morty',
}
const withSeries = (on: Parameters<TestBody>[1]): void => {
  on('fs.read', ($, e) => {
    const file = /([^/\\]+)\.md$/.exec(String((e as { path?: string }).path))?.[1] ?? ''
    return { value: `# X\n\n- **Series:** ${SITCOM_SERIES[file] ?? 'Misc'}\n` } as never
  })
}

test('pick with a typed name switches the character', { options: PICK }, async $ => {
  // Kramer first, so the random first character is never Chandler.
  await $.command.run({ command: 'tovar-sidekick:pick', args: 'kramer' } as never)
  const ran = await $.command.run({ command: 'tovar-sidekick:pick', args: 'chandler' } as never)
  expect(ran.text).toContain('Chandler is here now.')
  expect(await shows($, 'Chandler')).toBe(true)
})

test('a series with one character switches on the series pick', { options: PICK }, async ($, on) => {
  withSeries(on)
  on('session.surfaces', () => ({ value: ['terminal'] }) as never)
  on('session.start', ($, e) => ({ cwd: e.cwd }))
  on('command.register', ($, e) => ({ value: { command: e.name } }) as never)
  on('ui.open', () => ({ value: { isPlaced: true } }) as never)
  on('ui.close', () => ({ value: undefined }) as never)
  await $.session.start(SESSION as never)
  await $.command.run({ command: 'tovar-sidekick:pick', args: '' } as never)
  const ui = await $.ui.mount(pane('terminal'))
  await ui.select({ key: 'sidekick-pick-series', value: 'Rick and Morty' })
  await ui.unmount()
  expect(await shows($, 'Rick')).toBe(true)
})

test('pick takes the file slug, case ignored', { options: PICK }, async $ => {
  await $.command.run({ command: 'tovar-sidekick:pick', args: 'kramer' } as never)
  const ran = await $.command.run({ command: 'tovar-sidekick:pick', args: 'George-Costanza' } as never)
  expect(ran.text).toContain('George Costanza is here now.')
})

test('pick with an unknown name changes nothing', { options: PICK }, async $ => {
  const ran = await $.command.run({ command: 'tovar-sidekick:pick', args: 'nobody' } as never)
  expect(ran.text).toContain('No character named nobody in this bar.')
})

test('pick with a name from another bar says so', { options: PICK }, async $ => {
  const ran = await $.command.run({ command: 'tovar-sidekick:pick', args: 'kirby' } as never)
  expect(ran.text).toContain('Kirby is in the smash-bros bar, not this one.')
})

test('pick of the current character changes nothing and calls no model', { options: { bar: 'sitcoms' } }, async ($, on) => {
  let calls = 0
  on('model.complete', () => {
    calls += 1
    return { value: { isAnswered: true, text: 'Hi.', usage: USAGE } } as never
  })
  await $.command.run({ command: 'tovar-sidekick:pick', args: 'chandler' } as never)
  const before = calls
  const ran = await $.command.run({ command: 'tovar-sidekick:pick', args: 'Chandler' } as never)
  expect(ran.text).toContain('Chandler is already here.')
  expect(calls).toBe(before)
})

test('pick with the bar off points to the Bar setting', { options: { bar: 'off' } }, async $ => {
  const ran = await $.command.run({ command: 'tovar-sidekick:pick', args: '' } as never)
  expect(ran.text).toBe('No bar is on. Pick one with the Bar setting in /config.')
})

test('pick with no name in a headless run lists the series', { options: PICK }, async ($, on) => {
  withSeries(on)
  on('session.surfaces', () => ({ value: [] }) as never)
  let opened = 0
  on('ui.open', () => {
    opened += 1
    return { value: { isPlaced: true } } as never
  })
  const ran = await $.command.run({ command: 'tovar-sidekick:pick', args: '' } as never)
  expect(ran.text).toContain('Friends: ')
  expect(ran.text).toContain('Seinfeld: ')
  expect(opened).toBe(0)
})

test('pick with no name opens the series list, then the characters', { options: PICK }, async ($, on) => {
  withSeries(on)
  on('session.surfaces', () => ({ value: ['terminal'] }) as never)
  const opens: unknown[] = []
  on('session.start', ($, e) => ({ cwd: e.cwd }))
  on('command.register', ($, e) => ({ value: { command: e.name } }) as never)
  on('ui.open', ($, e) => {
    opens.push(e)
    return { value: { isPlaced: true } } as never
  })
  on('ui.close', () => ({ value: undefined }) as never)
  await $.session.start(SESSION as never)
  await $.command.run({ command: 'tovar-sidekick:pick', args: '' } as never)
  expect(opens[0]).toMatchObject({ id: 'sidekick-pick', focus: true, closeOnEscape: true })
  for (const surface of SURFACES) {
    const ui = await $.ui.mount(pane(surface))
    expect(await ui.find({ type: 'Select', key: 'sidekick-pick-series' })).toBeDefined()
    await ui.unmount()
  }
  const ui = await $.ui.mount(pane('terminal'))
  await ui.select({ key: 'sidekick-pick-series', value: 'Friends' })
  await ui.unmount()
  const names = await $.ui.mount(pane('terminal'))
  await names.select({ key: 'sidekick-pick-names', value: 'Chandler' })
  await names.unmount()
  expect(await shows($, 'Chandler')).toBe(true)
})

test('pick opens the pane after a reload, with no new session start', { options: PICK }, async ($, on) => {
  withSeries(on)
  let opened = 0
  on('session.surfaces', () => ({ value: ['terminal'] }) as never)
  on('ui.open', () => {
    opened += 1
    return { value: { isPlaced: true } } as never
  })
  const ran = await $.command.run({ command: 'tovar-sidekick:pick', args: '' } as never)
  expect(opened).toBe(1)
  expect(ran.text).toBeUndefined()
})
