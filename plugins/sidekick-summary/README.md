# sidekick-summary

A character above the prompt that shows what Claude is doing, then tells each turn in their own voice.

## Install

```
claude plugin marketplace add to-var/claude-plugins
claude plugin install sidekick-summary@tovar
```

Then restart Claude Code.

## How it works

A box shows above the prompt: the character's name, then a line in their own words, then the facts of the turn. One random character serves each session: they greet you, sum up your request in one sentence while Claude works, tell you about each turn and leave with a goodbye line at exit. A `/clear` picks a new one, and `/sidekick-summary:pick` lets you choose one. Each running subagent gets a character of its own, from the same series as the main one when the bar has others from it, shown on the bar and on its row in the agent list. The greeting, the sum-up of each request and each narration cost one small Haiku call each. The goodbye is a ready-made line, and your terminal may close before you can read it.

## Commands and settings

| Command or setting | What it does |
|---|---|
| `/sidekick-summary:narrate` | A recap of the whole session. |
| `/sidekick-summary:pick` | Change the character now: pick a series, then a character. Add a name (`/sidekick-summary:pick chandler`) to switch at once. |
| Bar (in `/config`) | `auto` (the default: the bar named like your active set, else `smash-bros`), `smash-bros`, `legendary-birds`, `sitcoms` or `off`. Run `/reload-plugins` after a change. |
| Narrate (in `/config`) | The greeting and the narration after each turn, on or off. |

## Where your data lives

The plugin keeps no files of its own. Claude Code stores the two settings. Each character's voice, emoji and color are in the plugin folder, under `bars/<bar>/characters`, so an update can replace your edits there.

With Bar on `auto`, it reads `<config>/customize/settings.json`, the file of the `customize` plugin, to learn the active set. It never writes there.
