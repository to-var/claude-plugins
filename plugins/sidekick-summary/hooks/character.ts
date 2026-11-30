import type { Mood } from '../types'

// `thinks`: what the character does on screen until their narration arrives.
// Leave it out to use generic ones (thinking, pondering, ...).
export type Character = { name: string; thinks?: string[] }

// A session has one character from any group; the groups only sort them.
export type Roster = Record<Mood, Character[]>
