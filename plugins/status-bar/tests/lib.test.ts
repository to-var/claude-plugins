import { expect, test } from 'claude-code/testing'
import { cachePercent, compact, countFiles, countTokens, diffOf, figuresOf, figuresWidth, graphLine, graphOf, modelName, prOf, projectOf, tokenLine, until } from '../hooks/lib'

const NOW = Date.parse('2026-11-28T12:00:00Z')
const at = (minutes: number) => new Date(NOW + minutes * 60_000).toISOString()

test('numbers are short', () => {
  expect(compact(950)).toBe('950')
  expect(compact(84200)).toBe('84.2k')
  expect(compact(1250000)).toBe('1.3M')
})

test('time to reset', () => {
  expect(until(at(130), NOW)).toBe('2h 10m')
  expect(until(at(76 * 60), NOW)).toBe('3d 4h')
  expect(until(at(5), NOW)).toBe('5m')
  expect(until(at(-5), NOW)).toBe('now')
})

test('codegraph status', () => {
  const json = JSON.stringify({ initialized: true, fileCount: 135, pendingChanges: { added: 0, modified: 1, removed: 1 } })
  expect(graphOf(json, 149)).toEqual({ state: 'ok', indexed: 135, notIndexed: 14, changed: 2 })
  expect(graphOf(json, 100)).toEqual({ state: 'ok', indexed: 135, notIndexed: 0, changed: 2 })
  expect(graphOf(json, undefined)).toEqual({ state: 'ok', indexed: 135, changed: 2 })
  expect(graphOf('{"initialized":false}', 3)).toEqual({ state: 'uninitialized' })
  expect(graphOf('not json', 3)).toEqual({ state: 'uninitialized' })
})

test('codegraph row', () => {
  expect(graphLine({ state: 'ok', indexed: 135, notIndexed: 14, changed: 2 })).toBe(
    '135 indexed | 14 not indexed | 2 changed',
  )
  expect(graphLine({ state: 'ok', indexed: 135, changed: 0 })).toBe('135 indexed | up to date')
  expect(graphLine({ state: 'uninitialized' })).toBe('not set up')
  expect(graphLine({ state: 'missing' })).toBe('not installed')
})

test('counting files and tokens', () => {
  expect(countFiles('a\0b\0')).toBe(2)
  expect(countFiles('')).toBe(0)
  const usage = { input_tokens: 1, output_tokens: 2, cache_creation_input_tokens: 3, cache_read_input_tokens: 99 }
  expect(countTokens(usage)).toBe(6)
})

test('token row sorts, marks running and cuts to the width', () => {
  const spenders = [
    { id: 'a', label: 'Explore', tokens: 12000, running: false },
    { id: 'main', label: 'main', tokens: 84200, running: false },
    { id: 'b', label: 'Banjo', tokens: 51500, running: true },
  ]
  expect(tokenLine(spenders, 92)).toBe('main 84.2k | Banjo 51.5k (running) | Explore 12.0k')
  expect(tokenLine(spenders, 22)).toBe('main 84.2k | +2 more')
  expect(tokenLine([{ id: 'b', label: 'Banjo', tokens: 0, running: true }], 72)).toBe('Banjo (running)')
  expect(tokenLine([], 72)).toBe('-')
})

test('one figure per group, with a mark ahead of pace', () => {
  const limits = [{ kind: 'seven_day', percentUsed: 71, resetsAt: at(76 * 60) }, { kind: 'five_hour', percentUsed: 18, resetsAt: at(130) }]
  const figures = figuresOf({ percent: 42, limits }, NOW)
  expect(figures.map(f => [f.label, f.value, f.note])).toEqual([
    ['Context', '42%', ''],
    ['Usage', '18%', '2h 10m'],
    ['Weekly Usage', '71% !', '3d 4h'],
  ])
  expect(figuresWidth(figures)).toBe(
    // Each group leads with an emoji two columns wide and a space.
    '[Context | 42%] [Usage | 18% | 2h 10m] [Weekly Usage | 71% ! | 3d 4h]'.length + 9,
  )
  expect(figuresOf({ percent: 80, limits: [] }, NOW)[0]?.value).toBe('80% !')
  expect(figuresOf({ limits: [] }, NOW).map(f => f.value)).toEqual(['-'])
})

test('a limit with no or a past reset time', () => {
  const [, none] = figuresOf({ limits: [{ kind: 'five_hour', percentUsed: 1 }] }, NOW)
  expect(none?.note).toBe('')
  const [, past] = figuresOf({ limits: [{ kind: 'five_hour', percentUsed: 1, resetsAt: at(-5) }] }, NOW)
  expect(past?.note).toBe('now')
})

test('a short model name', () => {
  expect(modelName('claude-sonnet-5-5')).toBe('Sonnet 5.5')
  expect(modelName('claude-opus-5-20260101[1m]')).toBe('Opus 5')
  expect(modelName('us.anthropic.claude-haiku-4-5-v1:0')).toBe('Haiku 4.5')
  expect(modelName('other-model')).toBe('other-model')
})

test('git branch and unsaved changes', () => {
  expect(projectOf('## main...origin/main [ahead 1]\n')).toEqual({ branch: 'main', dirty: false, ahead: 1 })
  expect(projectOf('## feat/a.b\n M x.ts\n')).toEqual({ branch: 'feat/a.b', dirty: true })
  expect(projectOf('## No commits yet on main\n?? a\n')).toEqual({ branch: 'main', dirty: true })
  expect(projectOf('## HEAD (no branch)\n')).toEqual({ branch: 'HEAD', dirty: false })
  expect(projectOf('')).toEqual({ dirty: false })
})

test('commits ahead and behind', () => {
  expect(projectOf('## a...o/a [ahead 4, behind 2]\n')).toEqual({ branch: 'a', dirty: false, ahead: 4, behind: 2 })
  expect(projectOf('## a...o/a [gone]\n')).toEqual({ branch: 'a', dirty: false })
})

test('changed lines', () => {
  expect(diffOf(' 3 files changed, 120 insertions(+), 34 deletions(-)\n')).toEqual({ added: 120, removed: 34 })
  expect(diffOf(' 1 file changed, 1 deletion(-)\n')).toEqual({ added: 0, removed: 1 })
  expect(diffOf('')).toEqual({ added: 0, removed: 0 })
})

test('only an open pull request shows', () => {
  const json = (more: object) => JSON.stringify({ number: 12, state: 'OPEN', isDraft: false, reviewDecision: '', ...more })
  expect(prOf(json({}))).toEqual({ number: 12, review: 'pending' })
  expect(prOf(json({ reviewDecision: 'APPROVED' }))).toEqual({ number: 12, review: 'approved' })
  expect(prOf(json({ reviewDecision: 'CHANGES_REQUESTED' }))).toEqual({ number: 12, review: 'changes requested' })
  expect(prOf(json({ isDraft: true }))).toEqual({ number: 12, review: 'draft' })
  expect(prOf(json({ state: 'MERGED' }))).toBe(undefined)
  expect(prOf('no pull requests found')).toBe(undefined)
})

test('the share of input read from cache', () => {
  expect(cachePercent({ read: 92, total: 100 })).toBe(92)
  expect(cachePercent({ read: 0, total: 0 })).toBe(undefined)
})

test('figures take traffic light colors, each with its own thresholds', () => {
  const colors = (percent: number) =>
    figuresOf({
      percent,
      limits: [{ kind: 'five_hour', percentUsed: percent }, { kind: 'seven_day', percentUsed: percent }],
    }, NOW).map(f => f.color)
  expect(colors(69)).toEqual(['green', 'green', 'green'])
  expect(colors(70)).toEqual(['yellow', 'yellow', 'yellow'])
  expect(colors(85)).toEqual(['red', 'yellow', 'yellow'])
  expect(colors(90)).toEqual(['red', 'red', 'red'])
  expect(figuresOf({ limits: [] }, NOW)[0]?.color).toBe(undefined)
})
