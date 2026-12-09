# tovar-customize

Change the wording Claude Code shows: spinner verbs, spinner tips, startup lines and subagent names.

## Install

Needs `python3`.

```
claude plugin marketplace add to-var/claude-plugins
claude plugin install tovar-customize@tovar
```

Then restart Claude Code.

## How it works

A **set** holds all four parts on one subject. You can apply a whole set, take each part from a different set, or give a part your own content. A small program writes the files and makes a backup first, so you never edit settings by hand.

## Commands

| Command | What it does |
|---|---|
| `/tovar-customize:all` | Make, apply, change, import, export and delete sets, or turn all four parts off. |
| `/tovar-customize:spinner` | Spinner verbs only. |
| `/tovar-customize:tips` | Spinner tips and their label only. |
| `/tovar-customize:startup` | Startup lines only. |
| `/tovar-customize:agents` | Subagent names only. |
| `/tovar-customize:undo` | See what is on, and restore a backup. |
| `/tovar-customize:global-claudemd` | Snippets of your global `CLAUDE.md`: make, change, enable, disable, reorder, delete or list. |

## Global CLAUDE.md snippets

Keep your global `CLAUDE.md` as small pieces you can turn on and off, for example commit rules, with `/tovar-customize:global-claudemd`. The text of each enabled snippet is copied into one marked block of `CLAUDE.md`. Text outside the block is never touched. You see a preview first, and a backup is made. If you change an enabled snippet, apply it again to update the block. A plain-writing snippet ships as a read-only example. This used to be the `memory-snippets` plugin.

## Where your data lives

`<config>` is your Claude config folder (`~/.claude`, or `CLAUDE_CONFIG_DIR`).

| Place | What is there |
|---|---|
| `<config>/tovar-customize` | Your sets, the record of what is on (`settings.json`), the files in use and all backups. `tovar-styles` uses this folder too. Moved from `<config>/customize` on first run, with a backup. |
| `<config>/settings.json` | Only the keys `spinnerVerbs`, `spinnerTipsOverride` and `companyAnnouncements` are written. |

`<config>/tovar-customize` survives uninstalling the plugin. Uninstalling does not turn anything off, so turn the parts off with `/tovar-customize:all` first if you want your old wording back.
