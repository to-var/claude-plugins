import { describe, expect, test } from 'claude-code/testing'

import { parseNames } from '../hooks/names-data'

const answer = (data: unknown, ok = true) => JSON.stringify({ ok, data })

describe('parseNames', () => {
  test('reads a good answer', () => {
    expect(parseNames(answer({ set: 'one', names: ['n'] }))).toEqual({ set: 'one', names: ['n'] })
  })
  test('custom names have no set', () => {
    expect(parseNames(answer({ set: null, names: ['n'] }))).toEqual({ set: null, names: ['n'] })
  })
  test('returns null for garbage, not-ok and missing fields', () => {
    expect(parseNames('oops')).toBeNull()
    expect(parseNames(answer({ set: 'one', names: ['n'] }, false))).toBeNull()
    expect(parseNames(answer({ set: 'one' }))).toBeNull()
    expect(parseNames(answer({ set: 'one', names: [1] }))).toBeNull()
  })
})
