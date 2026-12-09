import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Ask, Flight, Mood } from '../types'
import { BARS } from './bars'
import type { Character, Roster } from './character'
import { cast, chosen, everyone, fill, following, groups, match, pickAs, seat, setIn, START, turn } from './flight'
import { ASK_RULES, GIST_RULES, GREET_RULES, RECAP_RULES, TURN_RULES, caption, clip, doing, goodbyeOf, isSilent, lookIn, momentOf, questionsOf, seriesOf, shape, slug, tidy, transcript } from './narration'
import type { Look } from './narration'

const roll = (): number => crypto.getRandomValues(new Uint32Array(1))[0] ?? 0

const flight = atom({ plugin: 'sidekick-summary', key: 'flight' } as const, START('smash-bros'))
const ask = atom({ plugin: 'sidekick-summary', key: 'ask' } as const, { id: 0, open: false, scene: 0, text: null } as Ask)
// Counts questions in this load, so each one gets its own id.
let questions = 0
// Counts helpers starting in this load, to hold a character before they have an id.
let spawns = 0

// The bar the Bar setting picked when this module loaded; a change reloads it.
// With auto it is picked on first use, from the active set.
let bar = 'smash-bros'
let roster: Roster = BARS['smash-bros']!
let isAuto = false
let settled: Promise<void> | null = null

const show = (name: string): void => {
  bar = name
  roster = BARS[name]!
}

// The spinner set customize has on. Any failure reads as no set.
async function activeSet($: EngineInterface): Promise<string | null> {
  try {
    let config = await $.env.get('CLAUDE_CONFIG_DIR')
    if (!config) {
      const home = (await $.env.get('HOME')) || (await $.env.get('USERPROFILE'))
      config = `${home}/.claude`
    }
    const text = await $.fs.read(`${config}/customize/settings.json`)
    return typeof text === 'string' ? setIn(text) : null
  } catch {
    return null
  }
}

// Resolves once the bar to show is known. Call it before using bar or roster.
async function ready($: EngineInterface): Promise<void> {
  if (!isAuto) {
    return
  }
  settled ??= activeSet($).then(set => show(following(set, BARS)))
  await settled
}

// /sidekick-pick: its pane, and the list the pane shows now.
const PICK_PANE = 'sidekick-pick'
const PICK_DESCRIPTION = 'Pick the character above the prompt, from a list or by name'
let picking: { step: 'series' } | { step: 'names'; series: string } = { step: 'series' }

const named = (name: string): Character | undefined => everyone(roster).find(c => c.name === name)
// Before a character is picked, the first one stands in.
const whoOf = (now: Flight): Character => named(now.who) ?? everyone(roster)[0]!

async function land($: EngineInterface): Promise<Flight> {
  await ready($)
  return fill(await read($, flight), bar)
}

// Changes the state, giving the session its character first when it has none.
async function move($: EngineInterface, change: (now: Flight) => Flight): Promise<void> {
  await ready($)
  await update($, flight, (saved): Flight => change(seat(fill(saved, bar), roster, roll)))
}

// Profiles read this session; a reload starts fresh, so edits to a file show
// after /reload-plugins.
const profiles = new Map<string, string>()

async function profileOf($: EngineInterface, who: Character): Promise<string> {
  const key = `${bar}/${who.name}`
  const known = profiles.get(key)
  if (known !== undefined) {
    return known
  }
  try {
    const text = await $.fs.read(`${$.plugin.root}/bars/${bar}/characters/${slug(who.name)}.md`)
    if (typeof text !== 'string') {
      return `# ${who.name}`
    }
    profiles.set(key, text)
    return text
  } catch {
    return `# ${who.name}`
  }
}

async function lookOf($: EngineInterface, who: Character, mood: Mood): Promise<Look> {
  return lookIn(await profileOf($, who), mood)
}

async function voice(
  $: EngineInterface,
  who: Character,
  rules: string,
  context: string,
  maxTokens: number,
): Promise<string | null> {
  const profile = await profileOf($, who)
  // A failed call (no network, a denied call) counts as no answer, so the
  // facts line stays and /sidekick-narrate says the voice was lost.
  try {
    const r = await $.model.complete({
      model: 'haiku',
      system: rules,
      prompt: `Character profile:\n${profile}\n\n${context}`,
      maxTokens,
      timeoutMs: 20000,
    })
    return r.isAnswered ? r.text : null
  } catch {
    return null
  }
}

async function narrate($: EngineInterface, who: Character, scene: number, rules: string, context: string): Promise<void> {
  const text = await voice($, who, rules, context, 220)
  if (text === null) {
    return
  }
  const silent = isSilent(await profileOf($, who))
  await update($, flight, (state): Flight => {
    const now = fill(state, bar)
    // Once the state moved on, this narration is old news and is dropped.
    return now.scene === scene ? { ...now, narration: shape(text, silent, 360) } : now
  })
}

// One sentence on the request just asked, said while the work runs; dropped
// once the state moved to another scene.
async function sumUp($: EngineInterface, who: Character, scene: number, request: string): Promise<void> {
  if (request.trim() === '') {
    return
  }
  const text = await voice($, who, GIST_RULES, `Request:\n${clip(request, 2000)}`, 80)
  if (text === null) {
    return
  }
  const line = tidy(text.split(/\n+/).filter(l => l.trim() !== '').pop() ?? '', 160)
  if (line === '') {
    return
  }
  const said = isSilent(await profileOf($, who)) ? `(${line})` : line
  await update($, flight, (state): Flight => {
    const now = fill(state, bar)
    return now.scene === scene && now.mood === 'working' ? { ...now, gist: said } : now
  })
}

// Each character's series, read from their profiles.
async function seriesMap($: EngineInterface): Promise<Record<string, string>> {
  const pairs = await Promise.all(
    everyone(roster).map(async c => [c.name, seriesOf(await profileOf($, c))] as const),
  )
  return Object.fromEntries(pairs.filter((p): p is readonly [string, string] => p[1] !== null))
}

// The character's take on an open question; dropped if a newer question
// opened or this one closed first.
async function takeOn($: EngineInterface, who: Character, id: number, context: string): Promise<void> {
  const text = await voice($, who, ASK_RULES, context, 160)
  if (text === null) {
    return
  }
  const silent = isSilent(await profileOf($, who))
  await update($, ask, (now): Ask => (now.id === id && now.open ? { ...now, text: shape(text, silent, 220) } : now))
}

// The first words of a session, said once.
async function greet($: EngineInterface): Promise<void> {
  let isNew = false
  await move($, now => {
    isNew = !now.greeted
    return { ...now, greeted: true }
  })
  if (isNew) {
    const shown = await land($)
    void narrate($, whoOf(shown), shown.scene, GREET_RULES, 'The session starts now.').catch(() => undefined)
  }
}

// The character gets to work with fresh counts; resolves when the work began,
// with the state it began in.
async function startWork($: EngineInterface): Promise<{ at: number; now: Flight }> {
  let began = START(bar)
  await move($, now => {
    began = { ...turn(now, 'working', roll), tools: 0, failures: 0, seconds: null, narration: null, gist: null, ran: null }
    return began
  })
  return { at: await $.clock.now(), now: began }
}

// Hands the session to `name`; the newcomer greets when `greets` is true.
async function switchTo($: EngineInterface, name: string, greets: boolean): Promise<string> {
  const before = await land($)
  if (before.who === name) {
    return `${name} is already here.`
  }
  await move($, now => pickAs(now, name))
  if (greets) {
    await greet($)
  }
  const { emoji } = await lookOf($, whoOf(await land($)), before.mood)
  return `${emoji} ${name} is here now.`
}

export const register: Register = (on, options) => {
  const wanted = typeof options.bar === 'string' ? options.bar : 'auto'
  // Bar off (or a bar this version does not ship): every hook steps aside and
  // /sidekick-narrate says how to turn one on.
  isAuto = wanted === 'auto'
  settled = null
  const picked = chosen(wanted, BARS)
  const isOn = isAuto || picked !== null
  if (picked !== null) {
    show(picked)
  }
  const isNarrating = options.narrate !== false
  let startedAt = 0
  let asked = ''
  let toolsUsed: string[] = []
  // Only a session someone watches gets a sum-up of each request: a headless
  // run shows no bar, so the call would be wasted.
  let isWatched = false

  on('session.start', async ($, e, next) => {
    if (!isOn) {
      await $.command.register({ name: 'sidekick-narrate', description: 'The character above the prompt narrates the session' })
      await $.command.register({ name: 'sidekick-pick', description: PICK_DESCRIPTION })
      return next(e)
    }
    // The session gets its character here; a reload keeps it. A change of the
    // Bar setting picks one from the new bar.
    await move($, now => now)
    await $.command.register({
      name: 'sidekick-narrate',
      description: 'The character above the prompt narrates the whole session so far',
    })
    await $.command.register({ name: 'sidekick-pick', description: PICK_DESCRIPTION })
    const started = await next(e)
    isWatched = e.isInteractive === true
    if (isNarrating && e.isInteractive) {
      await greet($)
    }
    return started
  })

  // The goodbye is a ready-made line: the engine gives an exit very little time,
  // too little for a model call.
  on('session.end', async ($, e, next) => {
    if (!isOn) {
      return next(e)
    }
    try {
      const now = await land($)
      const who = whoOf(now)
      const profile = await profileOf($, who)
      $.ui.log(`${lookIn(profile, now.mood).emoji} ${who.name}: ${goodbyeOf(profile)}`)
      // After /clear the process goes on: the next conversation starts over.
      if (e.reason === 'clear') {
        await update($, flight, (): Flight => START(bar))
      }
    } catch {
      // A goodbye is decoration: it never holds up the exit.
    }
    return next(e)
  })

  // Each helper gets a character of its own, which also names its row.
  on('agent.spawn', async ($, e, next) => {
    if (!isOn) {
      return next(e)
    }
    spawns += 1
    const held = `starting-${spawns}`
    let name = ''
    await ready($)
    const series = await seriesMap($)
    await move($, now => {
      name = cast(now, roster, roll, series)
      return { ...now, crew: { ...now.crew, [held]: { name, thought: roll() } } }
    })
    let id: string | undefined
    try {
      const spawned = await next({ ...e, description: name })
      id = spawned.deny === undefined ? spawned.agentId : undefined
      return spawned
    } finally {
      await move($, now => {
        const { [held]: helper, ...crew } = now.crew
        return { ...now, crew: id === undefined || helper === undefined ? crew : { ...crew, [id]: helper } }
      })
    }
  }).catch(($, e, next) => next(e))

  on('command.run', { command: 'sidekick-narrate' }, async $ => {
    if (!isOn) {
      return { text: 'No bar is on. Pick one with the Bar setting in /config.' }
    }
    await move($, now => now)
    const now = await land($)
    const who = whoOf(now)
    const { emoji } = await lookOf($, who, now.mood)
    const messages = await $.session.messages()
    const story = Array.isArray(messages) ? transcript(messages, 12000) : ''
    if (story === '') {
      return { text: `${emoji} ${who.name} has nothing to narrate yet.` }
    }
    const text = await voice($, who, RECAP_RULES, `Session so far:\n${story}`, 400)
    if (text === null) {
      return { text: `${emoji} ${who.name} lost their voice. Try again.` }
    }
    const [said, thought] = shape(text, isSilent(await profileOf($, who)), 700).split('\n')
    return { text: `${emoji} ${who.name}: ${thought === undefined ? said : `“${said}”\n${thought}`}` }
  })

  on('command.run', { command: 'sidekick-pick' }, async ($, e) => {
    if (!isOn) {
      return { text: 'No bar is on. Pick one with the Bar setting in /config.' }
    }
    await move($, now => now)
    const typed = e.args.trim()
    if (typed !== '') {
      const found = match(roster, typed)
      if (found !== undefined) {
        return { text: await switchTo($, found.name, isNarrating && isWatched) }
      }
      const elsewhere = Object.entries(BARS).find(([name, r]) => name !== bar && match(r, typed) !== undefined)
      return {
        text: elsewhere
          ? `${match(elsewhere[1], typed)!.name} is in the ${elsewhere[0]} bar, not this one.`
          : `No character named ${typed} in this bar.`,
      }
    }
    const list = groups(roster, await seriesMap($))
    // A surface to draw on, asked now: a reload mid-session may skip session.start.
    if ((await $.session.surfaces()).length === 0) {
      return { text: list.map(g => `${g.series}: ${g.names.join(', ')}`).join('\n') }
    }
    picking = list.length === 1 ? { step: 'names', series: list[0]!.series } : { step: 'series' }
    await $.ui.open({ id: PICK_PANE, title: 'Pick a character', focus: true, closeOnEscape: true })
    return {}
  })

  on('ui.render', { component: 'Pane', requestId: PICK_PANE }, async ($, e) => {
    const { Box, Text, Select } = $.ui.resolve(e)
    const now = await land($)
    const list = groups(roster, await seriesMap($))
    if (picking.step === 'series') {
      return (
        <Box flexDirection="column">
          <Text bold>Pick a series</Text>
          <Select
            key={`${PICK_PANE}-series`}
            autoFocus
            options={list.map(g => ({ value: g.series, label: `${g.series} (${g.names.length})` }))}
            onSelect={value => {
              const names = list.find(g => g.series === value)?.names ?? []
              if (names.length === 1) {
                void switchTo($, names[0]!, isNarrating && isWatched).then(() => $.ui.close({ id: PICK_PANE })).catch(() => undefined)
                return
              }
              picking = { step: 'names', series: value }
              $.ui.invalidate('ui.render')
              void $.ui.open({ id: PICK_PANE, title: value, focus: true, closeOnEscape: true }).catch(() => undefined)
            }}
          />
        </Box>
      )
    }
    const series = picking.series
    const names = list.find(g => g.series === series)?.names ?? []
    return (
      <Box flexDirection="column">
        <Text bold>{series}</Text>
        <Select
          key={`${PICK_PANE}-names`}
          autoFocus
          value={names.includes(now.who) ? now.who : undefined}
          options={names.map(name => ({ value: name, label: name === now.who ? `${name} (now)` : name }))}
          onSelect={value => {
            void switchTo($, value, isNarrating && isWatched).then(() => $.ui.close({ id: PICK_PANE })).catch(() => undefined)
          }}
        />
      </Box>
    )
  })

  on('prompt.submit', async ($, e, next) => {
    // A slash command line is not work yet: a command that asks the model
    // starts a turn (below), and one that runs alone is met at command.run.
    if (!isOn || e.command !== undefined) {
      return next(e)
    }
    const began = await startWork($)
    startedAt = began.at
    asked = e.text
    toolsUsed = []
    if (isNarrating && isWatched) {
      void sumUp($, whoOf(began.now), began.now.scene, e.text).catch(() => undefined)
    }
    return next(e)
  }).catch(($, e, next) => next(e))

  on('turn.start', async ($, e, next) => {
    // A turn with no plain prompt before it, such as a command that asks the
    // model. Helper agents' turns are not the user's.
    if (isOn && e.agentId === undefined && (await land($)).mood !== 'working') {
      const began = await startWork($)
      startedAt = began.at
      asked = e.text
      toolsUsed = []
      if (isNarrating && isWatched) {
        void sumUp($, whoOf(began.now), began.now.scene, e.text).catch(() => undefined)
      }
    }
    return next(e)
  })

  // Built-in commands such as /compact run no model turn, so no turn ends.
  // When one prints output, the idle character sums it up.
  on('command.run', async ($, e, next) => {
    const ran = await next(e)
    if (isOn && isNarrating && e.command === 'clear') {
      await greet($).catch(() => undefined)
      return ran
    }
    if (!isOn || e.command === 'sidekick-narrate' || e.command === 'sidekick-pick' || typeof ran.text !== 'string' || ran.text.trim() === '') {
      return ran
    }
    try {
      const line = `/${e.command}${e.args === '' ? '' : ` ${e.args}`}`
      await move($, now => ({ ...turn(now, now.failures > 0 ? 'burning' : 'calm', roll), narration: null, ran: line }))
      if (isNarrating) {
        const shown = await land($)
        const exchange = clip(`User ran: ${line}\nOutput: ${ran.text}`, 4000)
        const context = `Outcome: the command finished\n\nLast exchange:\n${exchange}`
        void narrate($, whoOf(shown), shown.scene, TURN_RULES, context).catch(() => undefined)
      }
    } catch {
      // The bar is decoration: a failure here never touches the command.
    }
    return ran
  })

  // A question dialog: the character on screen reads it and gives a take on
  // the recommended option, or a line for the moment when none is.
  on('tool.call', { tool: 'AskUserQuestion' }, async ($, e, next) => {
    const { text, hasPick } = questionsOf((e as { questions?: unknown }).questions)
    if (!isOn || !isNarrating || text === '') {
      return next(e)
    }
    questions += 1
    const id = questions
    const shown = await land($)
    await update($, ask, (): Ask => ({ id, open: true, scene: shown.scene, text: null }))
    const context = `${hasPick ? 'One option is recommended.' : 'No option is recommended.'}\n\n${text}`
    void takeOn($, whoOf(shown), id, context).catch(() => undefined)
    try {
      return await next(e)
    } finally {
      try {
        await update($, ask, (now): Ask => (now.id === id ? { ...now, open: false, text: null } : now))
      } catch {
        // The take stays until the next question; the answer is what matters.
      }
    }
  })

  on('tool.call', async ($, e, next) => {
    if (!isOn) {
      return next(e)
    }
    toolsUsed.push(e.tool)
    const ran = await next(e)
    const hasFailed = ran.deny === undefined && ran.isError === true
    await move($, now => {
      return { ...now, tools: now.tools + 1, failures: now.failures + (hasFailed ? 1 : 0) }
    })
    return ran
  }).catch(($, e, next) => next(e))

  on('turn.complete', async ($, e, next) => {
    if (!isOn) {
      return next(e)
    }
    // A helper agent finishing is not the end of the user's turn: it only
    // takes its character off the bar.
    const helper = e.agentId
    if (helper !== undefined) {
      await move($, now => {
        const { [helper]: gone, ...crew } = now.crew
        return { ...now, crew }
      }).catch(() => undefined)
      return next(e)
    }
    const seconds = Math.round(((await $.clock.now()) - startedAt) / 1000)
    await move($, now => turn({ ...now, seconds }, now.failures > 0 ? 'burning' : 'calm', roll))
    const done = await next(e)
    if (isNarrating && e.answer.trim() !== '') {
      const tools = toolsUsed.length > 0 ? ` [tools: ${[...new Set(toolsUsed)].join(', ')}]` : ''
      const exchange = clip(`User: ${asked}\nAssistant: ${e.answer}${tools}`, 4000)
      const shown = await land($)
      const outcome =
        shown.failures > 0 ? `${shown.failures} of ${shown.tools} tool calls failed` : `success, ${shown.tools} tool calls`
      const context = `Outcome: ${outcome}\n\nLast exchange:\n${exchange}`
      void narrate($, whoOf(shown), shown.scene, TURN_RULES, context).catch(() => undefined)
    }
    return done
  })

  on('ui.render', { component: 'AskUserQuestion' }, async ($, e, next) => {
    const dialog = await next(e)
    if (!isOn || !isNarrating) {
      return dialog
    }
    const now = await read($, ask)
    if (!now.open) {
      return dialog
    }
    const shown = await land($)
    const who = whoOf(shown)
    const look = await lookOf($, who, shown.mood)
    const silent = isSilent(await profileOf($, who))
    const [said, thought] = now.text !== null && now.scene === shown.scene ? now.text.split('\n') : []
    const { Box, Text } = $.ui.resolve(e)
    return (
      <Box flexDirection="column">
        <Text color={look.color} bold>
          {look.emoji} {who.name}:
        </Text>
        <Text color={look.color}>- {said ?? doing(who, 0, 'reading', silent)}</Text>
        {thought !== undefined && <Text color={look.color}>  {thought}</Text>}
        {dialog}
      </Box>
    )
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (!isOn || e.props.hasSurvey) {
      return next(e)
    }

    const now = await land($)
    const who = whoOf(now)
    const look = await lookOf($, who, now.mood)
    const silent = isSilent(await profileOf($, who))
    const [said, thought] = now.narration === null ? [] : now.narration.split('\n')
    const crew = await Promise.all(
      Object.values(now.crew).flatMap(helper => {
        const other = named(helper.name)
        if (other === undefined) {
          return []
        }
        return [
          profileOf($, other).then(profile => ({
            name: helper.name,
            color: lookIn(profile, 'working').color,
            emoji: lookIn(profile, 'working').emoji,
            line: doing(other, helper.thought, 'helping', isSilent(profile)),
          })),
        ]
      }),
    )
    const { Box, Text } = $.ui.resolve(e)
    return (
      <Box flexDirection="column" borderStyle="round" paddingX={1} alignSelf="flex-start">
        <Text color={look.color} bold>
          {look.emoji} {who.name}:
        </Text>
        {said === undefined ? (
          <Box flexDirection="column">
            <Text color={look.color}>
              - {now.mood === 'working' && now.gist !== null ? now.gist : doing(who, now.thought, momentOf(now), silent)}
            </Text>
            <Text dimColor>{caption(now)}</Text>
          </Box>
        ) : (
          <Box flexDirection="column">
            <Text color={look.color}>- {said}</Text>
            {thought !== undefined && (
              <Box paddingLeft={2}>
                <Text color={look.color}>{thought}</Text>
              </Box>
            )}
          </Box>
        )}
        {crew.map(helper => (
          <Text color={helper.color}>
            ↳ {helper.emoji} {helper.name}: {helper.line}
          </Text>
        ))}
      </Box>
    )
  })

  on('ui.render', { component: 'AgentRow' }, async ($, e, next) => {
    if (!isOn) {
      return next(e)
    }
    await ready($)
    const who = named(e.props.description)
    if (who === undefined) {
      return next(e)
    }
    const { emoji } = await lookOf($, who, 'working')
    return next({ ...e, props: { ...e.props, label: `${emoji} ${who.name}` } })
  })
}
