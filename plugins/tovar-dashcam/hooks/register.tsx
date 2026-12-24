import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Job, Picture } from '../types'
import { COLORS, MARKS, headOf, isPng, isRun, overall, parseJob, pickJobs, revealCommand } from './lib'

const PANE = 'dashcam'
const TITLE = 'Dashcam'
const POLL_MS = 700
// How long to wait for a run in the background to write its first file.
const GRACE_MS = 30_000

const jobs = atom({ plugin: 'tovar-dashcam', key: 'jobs' } as const, [], { shape: 'jobs-1' })
const picture = atom({ plugin: 'tovar-dashcam', key: 'picture' } as const, null, { shape: 'picture-1' })

async function jobsFolder($: EngineInterface) {
  const config = await $.env.get('CLAUDE_CONFIG_DIR')
  const home = (await $.env.get('USERPROFILE')) ?? (await $.env.get('HOME')) ?? ''
  return `${config || `${home}/.claude`}/tovar-dashcam/jobs`
}

async function readJobs($: EngineInterface): Promise<Job[]> {
  const folder = await jobsFolder($)
  const entries = await $.fs.list(folder).catch(() => [])
  // File names start with the time, so the last names are the newest runs.
  const names = entries.map(entry => entry.name).filter(name => name.endsWith('.json')).sort().slice(-8)
  const texts = await Promise.all(names.map(name => $.fs.read(`${folder}/${name}`).catch(() => '')))
  return pickJobs(texts.map(parseJob), await $.session.id(), await $.clock.now())
}

async function refresh($: EngineInterface): Promise<Job[]> {
  const next = await readJobs($)
  if (JSON.stringify(next) !== JSON.stringify(await read($, jobs))) await update($, jobs, () => next)
  const newest = next.find(job => job.preview)
  const shown = await read($, picture)
  if (newest?.preview && shown?.id !== newest.id) {
    const bytes = await $.fs.read(newest.preview, { as: 'bytes' }).catch(() => null)
    if (bytes && isPng(bytes.base64)) await update($, picture, (): Picture => ({ id: newest.id, png: bytes.base64 }))
  }
  return next
}

let timer: { cancel: () => void } | null = null
let until = 0
let isReading = false

// Follow the status files until every run ended and no new one can still start.
async function watch($: EngineInterface) {
  until = (await $.clock.now()) + GRACE_MS
  if (timer) return
  timer = $.clock.every(POLL_MS, () => {
    if (isReading) return
    isReading = true
    void (async () => {
      const now = await $.clock.now()
      const isBusy = (await refresh($)).some(job => job.state === 'running')
      if (!isBusy && now > until) {
        timer?.cancel()
        timer = null
      }
    })()
      .catch(error => $.ui.log(`tovar-dashcam: ${error}`))
      .finally(() => { isReading = false })
  })
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'dashcam', description: 'Show the progress of the dashcam runs of this session' })
    // After a reload or a resume, pick up a run that is still going.
    if ((await refresh($).catch(() => [])).some(job => job.state === 'running')) await watch($)
    return next(e)
  })

  on('command.run', { command: 'dashcam' }, async $ => {
    await refresh($)
    await $.ui.open({ id: PANE, title: TITLE })
    await watch($)
    return { text: 'Dashcam pane opened.' }
  })

  on('tool.call', async ($, e, next) => {
    if (!isRun((e as { command?: unknown }).command)) return next(e)
    try {
      void $.ui.open({ id: PANE, title: TITLE })
      await watch($)
    } catch (error) {
      $.ui.log(`tovar-dashcam: ${error}`)
    }
    const result = await next(e)
    await refresh($).catch(error => $.ui.log(`tovar-dashcam: ${error}`))
    return result
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Button, Image, Progress, Text } = $.ui.resolve(e)
    const list = await read($, jobs)
    const shot = await read($, picture)
    const columns = Math.max(20, Math.min(120, (e.props.bodyColumns ?? 60) - 2))

    if (list.length === 0) return <Text dimColor>No dashcam runs in this session yet.</Text>

    return (
      <Box flexDirection="column" gap={1}>
        {list.map(job => (
          <Box key={job.id} flexDirection="column">
            <Text bold>{job.title}</Text>
            <Text color={COLORS[job.state]}>{headOf(job)}{job.message ? `. ${job.message}` : ''}</Text>
            {job.state === 'running' && job.steps.length > 1 && <Progress label="All" value={overall(job.steps)} />}
            {job.steps.map(step =>
              step.state === 'running' && job.state === 'running'
                ? (
                  <Box flexDirection="column">
                    <Progress label={step.label} value={step.value || undefined} />
                    {step.detail !== '' && <Text dimColor>  {step.detail}</Text>}
                  </Box>
                )
                : (
                  <Text color={COLORS[step.state]} dimColor={step.state === 'waiting'}>
                    {MARKS[step.state] ?? '-'} {step.label}{step.detail ? `  ${step.detail}` : ''}
                  </Text>
                ))}
            {job.warnings.map(text => <Text color="yellow">! {text}</Text>)}
            {shot?.id === job.id && <Image key={job.id} source={{ png: shot.png }} columns={columns} rows={Math.max(6, Math.round(columns / 3))} alt="Preview picture" />}
            {job.outputs.map(out => (
              <Box gap={1}>
                <Text wrap="truncate-middle">{out.path}</Text>
                <Button key={`${job.id}:${out.path}`} label="Show" onPress={async () => { await $.process.run(revealCommand(out.path)).catch(() => undefined) }} />
              </Box>
            ))}
          </Box>
        ))}
      </Box>
    )
  })
}
