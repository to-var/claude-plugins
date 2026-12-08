export type Mood = 'calm' | 'working' | 'burning'

export type Flight = {
  // The bar this state belongs to; another bar starts fresh.
  bar: string
  // The one character of this session; '' until one is picked.
  who: string
  greeted: boolean
  mood: Mood
  tools: number
  failures: number
  seconds: number | null
  // Picks the thinking action shown until the narration arrives.
  thought: number
  // Bumped on every change of state, so a late narration never lands on a
  // newer one.
  scene: number
  narration: string | null
  // A one-sentence sum-up of the request being worked on, in the character's
  // voice; null until it arrives, and cleared when the turn ends.
  gist: string | null
  // The slash command that ran last, shown on the facts line until the next
  // turn; null after a model turn.
  ran: string | null
  // The running helpers, by agent id.
  crew: Record<string, Helper>
}

export type Helper = { name: string; thought: number }

// The character's take on an open question dialog.
export type Ask = {
  // Bumped per question, so a late take never lands on a newer one.
  id: number
  open: boolean
  // The scene the take was asked from: it shows only under that character.
  scene: number
  text: string | null
}

declare module 'claude-code' {
  interface PluginState {
    'sidekick-summary': { flight: Flight; ask: Ask }
  }
}
