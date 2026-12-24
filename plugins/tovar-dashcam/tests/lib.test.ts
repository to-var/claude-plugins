import { describe, expect, test } from 'claude-code/testing'

import { clock, headOf, isRun, overall, parseJob, pickJobs, revealCommand } from '../hooks/lib'

const raw = { v: 1, id: '5-1', session: 's', kind: 'sessions', title: 'Join', state: 'running', startedAt: 5, updatedAt: 65_005, steps: [], warnings: [], outputs: [], preview: null, message: '' }

describe('which commands open the pane', () => {
  test('the runs do, on every shell', () => {
    expect(isRun('python3 "/x/tovar-dashcam/1.0.0/scripts/dashcam.py" join /card --out /v')).toBe(true)
    expect(isRun('python "C:\\x\\tovar-dashcam\\scripts\\dashcam.py" plates a.mp4')).toBe(true)
  })
  test('quick lists and other commands do not', () => {
    expect(isRun('python3 "/x/tovar-dashcam/scripts/dashcam.py" preview /card')).toBe(false)
    expect(isRun('grep render /x/tovar-dashcam/scripts/dashcam.py')).toBe(false)
    expect(isRun(undefined)).toBe(false)
  })
})

test('a half written or foreign file is skipped', () => {
  expect(parseJob('{"v": 1, "id"')).toBe(null)
  expect(parseJob('{"v": 2}')).toBe(null)
  expect(parseJob('null')).toBe(null)
  expect(parseJob(JSON.stringify(raw))?.id).toBe('5-1')
})

test('only runs of this session show, newest first, and a silent one is stopped', () => {
  const job = (id: string, more = {}) => parseJob(JSON.stringify({ ...raw, id, ...more }))
  const found = pickJobs([job('a'), job('b', { startedAt: 9, updatedAt: 90_000 }), job('c', { session: 'other' }), null], 's', 91_000)
  expect(found.map(j => `${j.id} ${j.state}`)).toEqual(['b running', 'a stopped'])
})

test('figures read well', () => {
  expect(clock(65_000)).toBe('1:05')
  expect(clock(3_725_000)).toBe('1:02:05')
  expect(overall([{ label: 'a', value: 1, state: 'done', detail: '' }, { label: 'b', value: 0.5, state: 'running', detail: '' }])).toBe(0.75)
  expect(headOf(parseJob(JSON.stringify(raw))!)).toBe('Working, 1:05')
  expect(headOf(parseJob(JSON.stringify({ ...raw, state: 'done' }))!)).toBe('Done in 1:05')
})

test('a file is shown with the tool of the computer', () => {
  expect(revealCommand('C:\\v\\a.mp4')).toEqual(['explorer.exe', '/select,C:\\v\\a.mp4'])
  expect(revealCommand('/Users/me/a.mp4')).toEqual(['open', '-R', '/Users/me/a.mp4'])
  expect(revealCommand('/home/me/a.mp4')).toEqual(['xdg-open', '/home/me'])
})
