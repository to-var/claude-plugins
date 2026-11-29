# answer-styles

Change how Claude words its answers, with output styles.

## Install

Needs `python3`.

```
claude plugin marketplace add to-var/claude-plugins
claude plugin install answer-styles@tovar
```

This installs `customize` too. Then restart Claude Code.

## How it works

A style is a short text of instructions. One style is active at a time. Applying it copies it into your output styles folder and selects it. You see a preview first, and a backup is made. The ELI5 style ships as a read-only example: copy it to make it yours.

## Commands

| Command | What it does |
|---|---|
| `/answer-styles:manage` | Make, change, apply, turn off, delete and list styles. |
| `/customize:undo` | Restore a backup. |

## Where your data lives

`<config>` is your Claude config folder (`~/.claude`, or `CLAUDE_CONFIG_DIR`).

| Place | What is there |
|---|---|
| `<config>/customize/styles` | Your own styles. |
| `<config>/customize` | The record of what is on, and the backups. |
| `<config>/output-styles/customize-<name>.md` | The applied style. |
| `<config>/settings.json` | Only the key `outputStyle` is written. |

`<config>/customize` survives uninstalling the plugin. The applied style stays on, so turn it off first if you do not want that.
