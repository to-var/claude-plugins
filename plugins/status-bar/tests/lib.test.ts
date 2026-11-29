import { expect, test } from 'claude-code/testing'
import { barsOf, barsWidth, compact, countFiles, countTokens, graphLine, graphOf, setName, tokenLine, track, until } from '../hooks/lib'
import { paletteOf, swatchOf } from '../hooks/palettes'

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

const text = (parts: { text: string }[]) => parts.map(p => p.text).join('')

test('the track shows use and the time marker', () => {
  expect(text(track(18, 0.567))).toBe('━▶╌│╌╌')
  expect(text(track(71, 0.548))).toBe('━━━│▶╌')
  expect(text(track(0))).toBe('▶╌╌╌╌╌')
  expect(text(track(140))).toBe('━━━━━▶')
  expect(text(track(undefined))).toBe('╌╌╌╌╌╌')
  // The head wins over the marker.
  expect(text(track(50, 0.5))).toBe('━━━▶╌╌')
})

test('one bar per figure, with pace for the limits', () => {
  const limits = [{ kind: 'seven_day', percentUsed: 71, resetsAt: at(76 * 60) }, { kind: 'five_hour', percentUsed: 18, resetsAt: at(130) }]
  const bars = barsOf({ percent: 42, limits }, NOW)
  expect(bars.map(b => [b.label, b.value, b.note, b.hot])).toEqual([
    ['Context', '42%', '', false],
    ['Usage', '18%', '2h 10m', false],
    ['Weekly', '71%', '3d 4h', true],
  ])
  expect(barsWidth(bars)).toBe(84)
  expect(bars.map(b => b.section)).toEqual(['context', 'usage', 'weekly'])
  expect(barsOf({ percent: 85, limits: [] }, NOW)[0]?.hot).toBe(true)
  expect(barsOf({ limits: [] }, NOW).map(b => b.value)).toEqual(['-'])
})

test('a limit with no or a past reset time', () => {
  const [, none] = barsOf({ limits: [{ kind: 'five_hour', percentUsed: 1 }] }, NOW)
  expect(none?.note).toBe('')
  const [, past] = barsOf({ limits: [{ kind: 'five_hour', percentUsed: 1, resetsAt: at(-5) }] }, NOW)
  expect(past?.note).toBe('now')
  expect(barsWidth(barsOf({ limits: [] }, NOW))).toBe('▐ Context ▕╌╌╌╌╌╌▏ - ▌'.length)
})

test('the active set name', () => {
  const master = JSON.stringify({ format: 1, spinner: { set: 'zelda' } })
  const state = JSON.stringify({ theme: 'smash-bros' })
  const settings = JSON.stringify({ spinnerTipsOverride: { tipsFile: 'C:/x/tovar-themes/pop/tips.json' } })
  expect(setName(master, state, settings)).toBe('zelda')
  expect(setName(undefined, state, settings)).toBe('smash-bros')
  expect(setName(undefined, undefined, settings)).toBe('pop')
  // With a master, the old state is out of date.
  expect(setName('{"format":1}', state, undefined)).toBe(undefined)
  expect(setName('broken', undefined, 'broken')).toBe(undefined)
})

test('section colors, with the fill for other sets', () => {
  expect(swatchOf('smash-bros', 'weekly')).toEqual({ bg: '#e69903', text: '#000000' })
  expect(swatchOf('zelda', 'tokens')).toEqual({ bg: '#ffd700', text: '#000000' })
  expect(swatchOf('toString', 'usage')).toEqual({ bg: paletteOf(undefined).fill, text: '#000000' })
  expect(swatchOf(undefined, 'context')).toEqual({ bg: paletteOf(undefined).fill, text: '#000000' })
})

test('colors of a set, with a default', () => {
  expect(paletteOf('smash-bros')).toEqual({ fill: '#d78700', hot: '#ff0000', dim: '#808080' })
  expect(paletteOf('unknown')).toEqual(paletteOf(undefined))
  expect(paletteOf('toString')).toEqual(paletteOf(undefined))
})
