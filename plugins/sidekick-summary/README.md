# sidekick-summary

A character above the prompt that shows what Claude is doing, then tells each turn in their own voice.

## Install

```
claude plugin marketplace add to-var/claude-plugins
claude plugin install sidekick-summary@tovar
```

Then restart Claude Code.

## How it works

Two lines show above the prompt, in a box. The character changes when Claude is idle, working or after a failed tool call. After each turn a short narration appears. It costs one small Haiku call per turn.

## Commands and settings

| Command or setting | What it does |
|---|---|
| `/sidekick-summary:narrate` | A recap of the whole session. |
| Bar (in `/config`) | `smash-bros`, `legendary-birds`, `sitcoms` or off. Run `/reload-plugins` after a change. |
| Narrate (in `/config`) | Narration after each turn, on or off. |

## Where your data lives

The plugin keeps no files of its own. Claude Code stores the two settings. Each character's voice, emoji and color are in the plugin folder, under `bars/<bar>/characters`, so an update can replace your edits there.

It does not use `<config>/customize`, the folder of the `customize` plugin. That folder survives uninstalling any of these plugins.
