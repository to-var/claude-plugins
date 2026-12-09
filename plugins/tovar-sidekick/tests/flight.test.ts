import { describe, expect, test } from 'claude-code/testing'

import { cast, chosen, everyone, fill, following, groups, match, pickAs, seat, setIn, START, turn } from '../hooks/flight'
import type { Roster } from '../hooks/character'

const ROSTER: Roster = {
  calm: [{ name: 'A' }, { name: 'B' }, { name: 'C' }],
  working: [{ name: 'W' }],
  burning: [{ name: 'X' }],
}
let n = 0
const roll = (): number => (n += 7)

describe('bar state', () => {
  test('state from another bar starts fresh', () => {
    const saved = { bar: 'old', who: 'A', greeted: true, narration: 'old', crew: { a1: { name: 'B', thought: 1 } } }
    const now = fill(saved as never, 'new')
    expect(now.bar).toBe('new')
    expect(now.who).toBe('')
    expect(now.greeted).toBe(false)
    expect(now.narration).toBe(null)
    expect(now.crew).toEqual({})
  })

  test('state with missing or broken fields fills in, never undefined', () => {
    const now = fill({ bar: 'new', mood: 'calm', tools: 3, crew: { a: null, b: { name: 3 }, c: { name: 'B' } } } as never, 'new')
    expect(now.narration).toBe(null)
    expect(now.scene).toBe(0)
    expect(now.who).toBe('')
    expect(now.crew).toEqual({ c: { name: 'B', thought: 0 } })
  })

  test('a character is picked once and then stays', () => {
    const first = seat(fill({}, 'b'), ROSTER, roll)
    expect(everyone(ROSTER).map(c => c.name)).toContain(first.who)
    expect(seat(turn(first, 'working', roll), ROSTER, roll).who).toBe(first.who)
    expect(seat(turn(first, 'burning', roll), ROSTER, roll).who).toBe(first.who)
  })

  test('a character the roster no longer holds is replaced', () => {
    const now = seat({ ...fill({}, 'b'), who: 'Gone', greeted: true }, ROSTER, roll)
    expect(everyone(ROSTER).map(c => c.name)).toContain(now.who)
    expect(now.greeted).toBe(false)
  })

  test('a turn changes the mood and the scene, not the character', () => {
    const now = turn({ ...fill({}, 'b'), who: 'A', narration: 'x' }, 'working', roll)
    expect(now.mood).toBe('working')
    expect(now.scene).toBe(1)
    expect(now.who).toBe('A')
  })

  test('a helper gets a character nobody else has', () => {
    let now = { ...fill({}, 'b'), who: 'A' }
    const taken: string[] = []
    for (let i = 0; i < 4; i += 1) {
      const name = cast(now, ROSTER, roll)
      taken.push(name)
      now = { ...now, crew: { ...now.crew, [`a${i}`]: { name, thought: 0 } } }
    }
    expect([...taken].sort()).toEqual(['B', 'C', 'W', 'X'])
    // Everyone is busy: repeat a helper, never the main character.
    expect(cast(now, ROSTER, roll)).not.toBe('A')
  })

  test('a roster of one shares its only character', () => {
    const one: Roster = { calm: [{ name: 'A' }], working: [], burning: [] }
    expect(cast({ ...fill({}, 'b'), who: 'A' }, one, roll)).toBe('A')
  })

  test('only a bar the list really holds is on', () => {
    const bars = { real: ROSTER }
    expect(chosen('real', bars)).toBe('real')
    expect(chosen('off', bars)).toBe(null)
    expect(chosen('no-such-bar', bars)).toBe(null)
    expect(chosen('toString', bars)).toBe(null)
    expect(chosen('__proto__', bars)).toBe(null)
    expect(chosen(undefined, bars)).toBe(null)
  })
})

describe('the auto Bar value', () => {
  const bars = { 'smash-bros': ROSTER, sitcoms: ROSTER }

  test('the bar named like the active set shows, else smash-bros', () => {
    expect(following('sitcoms', bars)).toBe('sitcoms')
    expect(following('movies', bars)).toBe('smash-bros')
    expect(following('toString', bars)).toBe('smash-bros')
    expect(following(null, bars)).toBe('smash-bros')
  })

  test('the active set is the spinner set of the customize settings', () => {
    expect(setIn('{"format": 1, "spinner": {"set": "sitcoms"}}')).toBe('sitcoms')
    for (const text of ['', 'not json', 'null', '[]', '{"format": 2, "spinner": {"set": "sitcoms"}}',
      '{"format": 1}', '{"format": 1, "spinner": null}', '{"format": 1, "spinner": {"set": 3}}']) {
      expect(setIn(text)).toBe(null)
    }
  })

  test('a helper comes from the main character series when the bar has one', () => {
    const roster = { calm: [{ name: 'A' }, { name: 'B' }], working: [{ name: 'C' }], burning: [] }
    const series = { A: 'X', B: 'Y', C: 'X' }
    const now = { ...fill({}, 'b'), who: 'A' }
    for (let n = 0; n < 6; n++) {
      expect(cast(now, roster, () => n, series)).toBe('C')
    }
    expect(cast({ ...now, who: 'B' }, roster, () => 0, series)).not.toBe('B')
  })
})

test('characters are grouped by series, Other last', () => {
  const r = { calm: [{ name: 'A' }, { name: 'B' }], working: [{ name: 'C' }], burning: [] }
  expect(groups(r, { A: 'Y', C: 'X' })).toEqual([
    { series: 'X', names: ['C'] },
    { series: 'Y', names: ['A'] },
    { series: 'Other', names: ['B'] },
  ])
})

test('a typed name matches the name or the slug, case ignored', () => {
  const r = { calm: [{ name: 'George Costanza' }], working: [], burning: [] }
  expect(match(r, ' george costanza ')?.name).toBe('George Costanza')
  expect(match(r, 'George-Costanza')?.name).toBe('George Costanza')
  expect(match(r, 'kramer')).toBeUndefined()
  expect(match(r, '')).toBeUndefined()
})

test('a pick switches the character and greets again', () => {
  const now = { ...START('sitcoms'), who: 'Dwight', greeted: true, narration: 'x', gist: 'y' }
  expect(pickAs(now, 'Chandler')).toMatchObject({ who: 'Chandler', greeted: false, narration: null, gist: null })
  expect(pickAs(now, 'Dwight')).toBe(now)
})
