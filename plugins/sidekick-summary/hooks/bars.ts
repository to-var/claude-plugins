// Every bar, by the name the Bar setting uses. Written by tools/bars.py.
import type { Roster } from './character'
import { ROSTER as bar0 } from '../bars/legendary-birds/roster'
import { ROSTER as bar1 } from '../bars/sitcoms/roster'
import { ROSTER as bar2 } from '../bars/smash-bros/roster'

export const BARS: Record<string, Roster> = {
  'legendary-birds': bar0,
  'sitcoms': bar1,
  'smash-bros': bar2,
}
