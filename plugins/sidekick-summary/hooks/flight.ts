import type { Flight, Helper, Mood } from '../types'
import type { Character, Roster } from './character'
import { slug } from './narration'

export const START = (bar: string): Flight => ({
  bar,
  who: '',
  greeted: false,
  mood: 'calm',
  tools: 0,
  failures: 0,
  seconds: null,
  thought: 0,
  scene: 0,
  narration: null,
  gist: null,
  ran: null,
  crew: {},
})

const whole = (value: unknown, fallback: number): number =>
  typeof value === 'number' && Number.isInteger(value) ? value : fallback

const crewOf = (saved: unknown): Record<string, Helper> =>
  Object.fromEntries(
    Object.entries((saved ?? {}) as Record<string, Partial<Helper> | null>).flatMap(([id, helper]) =>
      typeof helper?.name === 'string' ? [[id, { name: helper.name, thought: whole(helper.thought, 0) }]] : [],
    ),
  )

// Saved state can come from an older version or another bar: fill what is
// missing, and start over with the character when the bar changed.
export const fill = (saved: Partial<Flight>, bar: string): Flight => {
  const sameBar = saved.bar === bar
  return {
    bar,
    who: sameBar && typeof saved.who === 'string' ? saved.who : '',
    greeted: sameBar && saved.greeted === true,
    mood: saved.mood === 'working' || saved.mood === 'burning' ? saved.mood : 'calm',
    tools: whole(saved.tools, 0),
    failures: whole(saved.failures, 0),
    seconds: typeof saved.seconds === 'number' ? saved.seconds : null,
    thought: whole(saved.thought, 0),
    scene: whole(saved.scene, 0),
    narration:
      sameBar && typeof saved.narration === 'string' && saved.narration.trim() !== '' ? saved.narration : null,
    gist: sameBar && typeof saved.gist === 'string' && saved.gist.trim() !== '' ? saved.gist : null,
    ran: typeof saved.ran === 'string' && saved.ran !== '' ? saved.ran : null,
    crew: sameBar ? crewOf(saved.crew) : {},
  }
}

// Every character of a bar, whatever group they are listed in.
export const everyone = (roster: Roster): Character[] => [...roster.calm, ...roster.working, ...roster.burning]

const oneOf = <T,>(pool: T[], roll: () => number): T | undefined => pool[roll() % pool.length]

// Gives the session its character, once: it stays until the bar changes.
export const seat = (now: Flight, roster: Roster, roll: () => number): Flight => {
  const all = everyone(roster)
  if (all.some(c => c.name === now.who)) {
    return now
  }
  return { ...now, who: oneOf(all, roll)?.name ?? '', greeted: false }
}

// A character for a new helper: one nobody has, from the main character's
// series when the bar has others from it (`series` maps names to series).
// When everyone is busy, helpers share, but never with the main character
// (unless the bar has only one).
export const cast = (
  now: Flight,
  roster: Roster,
  roll: () => number,
  series: Record<string, string> = {},
): string => {
  const all = everyone(roster).map(c => c.name).filter(name => name !== now.who)
  const mine = series[now.who]
  const kin = mine === undefined ? [] : all.filter(name => series[name] === mine)
  const others = kin.length > 0 ? kin : all
  const taken = new Set(Object.values(now.crew).map(helper => helper.name))
  const free = others.filter(name => !taken.has(name))
  return oneOf(free.length > 0 ? free : others, roll) ?? now.who
}

// Moves to `mood` with a fresh thinking action.
export const turn = (now: Flight, mood: Mood, roll: () => number): Flight =>
  ({ ...now, mood, thought: roll(), scene: now.scene + 1, gist: mood === 'working' ? now.gist : null })

// The set whose spinner verbs are on, read from customize's settings.json, or
// null: a missing, broken or newer file names none.
export const setIn = (text: string): string | null => {
  try {
    const data = JSON.parse(text) as { format?: unknown; spinner?: { set?: unknown } | null } | null
    const name = data?.format === 1 ? data.spinner?.set : null
    return typeof name === 'string' && name !== '' ? name : null
  } catch {
    return null
  }
}

// The bar the auto Bar value shows: the one named like the active set, else smash-bros.
export const following = (set: string | null, bars: Record<string, Roster>): string =>
  chosen(set, bars) ?? 'smash-bros'

// The bar a Bar setting names, or null when it is off or names no bar in the
// list (an inherited object key such as toString counts as no bar).
export const chosen = (wanted: unknown, bars: Record<string, Roster>): string | null =>
  typeof wanted === 'string' && wanted !== 'off' && Object.hasOwn(bars, wanted) ? wanted : null

// The bar's characters by series for the pick list: series by name, the ones
// with no series under Other at the end, names in roster order.
export const groups = (roster: Roster, series: Record<string, string>): { series: string; names: string[] }[] => {
  const byName = new Map<string, string[]>()
  for (const { name } of everyone(roster)) {
    const key = series[name] ?? 'Other'
    byName.set(key, [...(byName.get(key) ?? []), name])
  }
  return [...byName.entries()]
    .sort(([a], [b]) => (a === 'Other' ? 1 : b === 'Other' ? -1 : a.localeCompare(b)))
    .map(([key, names]) => ({ series: key, names }))
}

// The character a typed name means: the name or the file slug, case ignored.
export const match = (roster: Roster, typed: string): Character | undefined => {
  const wanted = slug(typed.trim())
  return wanted === '' ? undefined : everyone(roster).find(c => slug(c.name) === wanted)
}

// Hands the session to `name`, who greets again; the same character changes nothing.
export const pickAs = (now: Flight, name: string): Flight =>
  name === now.who ? now : { ...now, who: name, greeted: false, narration: null, gist: null }
