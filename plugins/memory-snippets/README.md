# memory-snippets

Keep your global `CLAUDE.md` as small pieces you can turn on and off, for example commit rules.

## Install

Needs `python3`.

```
claude plugin marketplace add to-var/claude-plugins
claude plugin install memory-snippets@tovar
```

This installs `customize` too. Then restart Claude Code.

## How it works

The text of each enabled snippet is copied into one marked block of `CLAUDE.md`. Text outside the block is never touched. You see a preview first, and a backup is made. If you change an enabled snippet, apply it again to update the block. A plain-writing snippet ships as a read-only example.

## Commands

| Command | What it does |
|---|---|
| `/memory-snippets:manage` | Make, change, enable, disable, reorder, delete and list snippets. |
| `/customize:undo` | Restore a backup. |

## Where your data lives

`<config>` is your Claude config folder (`~/.claude`, or `CLAUDE_CONFIG_DIR`).

| Place | What is there |
|---|---|
| `<config>/customize/memory` | Your own snippets. |
| `<config>/customize/memory.md` | The enabled snippets, as they go into the block. |
| `<config>/customize` | Also the backups. |
| `<config>/CLAUDE.md` | The block between `<!-- customize:start -->` and `<!-- customize:end -->`. |

`<config>/customize` survives uninstalling the plugin. The block stays in `CLAUDE.md`, so disable your snippets first if you do not want it.
