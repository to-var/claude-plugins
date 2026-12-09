import type { Roster } from '../../hooks/character'

// `thinks`: what the character does on screen until their narration arrives.
// Shown as "I'm <action> ...", so write "my", never "his", "her" or "their".
// Leave it out to use generic ones (thinking, pondering, ...).

// One character from any group serves the whole session; subagents get others.
// calm, working and burning only group them by temper.
// Each name needs a profile in characters/<name-as-slug>.md.
// TODO(tovar-sidekick-add): replace these example characters with the real roster.
export const ROSTER: Roster = {
  calm: [{ name: 'Idle Example', thinks: ['sipping tea', 'watching the clouds'] }],
  working: [{ name: 'Busy Example', thinks: ['rolling up my sleeves', 'sharpening pencils'] }],
  burning: [{ name: 'Oops Example', thinks: ['sulking', 'muttering darkly'] }],
}
