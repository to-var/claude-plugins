import type { NamesData } from '../types'

const isTexts = (v: unknown): v is string[] => Array.isArray(v) && v.every(x => typeof x === 'string')

export const parseNames = (stdout: string): NamesData | null => {
  try {
    const out = JSON.parse(stdout)
    const d = out?.data
    if (out?.ok !== true || !isTexts(d?.names)) return null
    return { set: typeof d.set === 'string' ? d.set : null, names: d.names }
  } catch {
    return null
  }
}
