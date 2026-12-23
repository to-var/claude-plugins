import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

// Kept for this session only: a new or resumed session starts with it off.
const auto = atom({ plugin: 'tovar-git', key: 'auto' } as const, false)

const WARNING = '🚨 🤖 [Git auto mode: ON] 🚀'
const OFF_NOTE =
  'The user turned git auto mode OFF. Its rules no longer apply. Follow the normal rules again, such as asking before a commit, push, merge or tag.'

const rulesPath = ($: EngineInterface) => `${$.plugin.root}/rules.md`

// Sent with each prompt, so the mode outlives a compaction of the conversation.
const reminder = ($: EngineInterface) =>
  `Git auto mode is ON (the user typed /tovar-git:auto). When the task is finished, ship it by the git auto mode rules. If you no longer see those rules, read ${rulesPath($)} first.`

async function turn($: EngineInterface, isOn: boolean) {
  await update($, auto, () => isOn)
  $.ui.status(isOn ? WARNING : undefined)
}

export const register: Register = on => {
  // A reload keeps the state but drops the pinned line.
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    if (await read($, auto)) $.ui.status(WARNING)
    return started
  })

  on('classic.SessionStart', async ($, e, next) => {
    if (e.source === 'clear' || e.source === 'resume') await turn($, false)
    return next(e)
  })

  on('command.run', { command: 'tovar-git:auto' }, async ($, e) => {
    const isOn = await read($, auto)
    const word = e.args.trim().toLowerCase()
    if (word === 'status') return { text: `Git auto mode is ${isOn ? 'ON' : 'OFF'}.` }
    if (word !== '' && word !== 'on' && word !== 'off') {
      return { text: 'Use /tovar-git:auto on, off or status. With no word it switches.' }
    }
    if (word === 'off' || (word === '' && isOn)) {
      await turn($, false)
      return { text: 'Git auto mode: OFF. Claude asks again before git steps.', context: [OFF_NOTE] }
    }
    // Read before the switch: with no rules, the mode must not turn on.
    const rules = await $.fs.read(rulesPath($))
    await turn($, true)
    return {
      text: `${WARNING}\nClaude now ships each finished task: branch, commit, push, PR, merge, and the tag or release if the repo uses them, with no questions. It stops if a check fails. Turn it off with /tovar-git:auto off.`,
      context: [rules],
    }
  })

  on('prompt.submit', async ($, e, next) => {
    if (!(await read($, auto))) return next(e)
    return next({ ...e, context: [...(e.context ?? []), reminder($)] })
  })
}
