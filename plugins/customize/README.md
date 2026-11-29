# customize

Change the wording Claude Code shows: spinner verbs, spinner tips, startup lines and subagent names.

## Install

Needs `python3`.

```
claude plugin marketplace add to-var/claude-plugins
claude plugin install customize@tovar
```

Then restart Claude Code.

## How it works

A **set** holds all four parts on one subject. You can apply a whole set, take each part from a different set, or give a part your own content. A small program writes the files and makes a backup first, so you never edit settings by hand.

## Commands

| Command | What it does |
|---|---|
| `/customize:all` | Make, apply, change, import, export and delete sets, or turn all four parts off. |
| `/customize:spinner` | Spinner verbs only. |
| `/customize:tips` | Spinner tips and their label only. |
| `/customize:startup` | Startup lines only. |
| `/customize:agent-names` | Subagent names only. |
| `/customize:undo` | See what is on, and restore a backup. |

## Where your data lives

`<config>` is your Claude config folder (`~/.claude`, or `CLAUDE_CONFIG_DIR`).

| Place | What is there |
|---|---|
| `<config>/customize` | Your sets, the record of what is on (`settings.json`), the files in use and all backups. `answer-styles` and `memory-snippets` use this folder too. |
| `<config>/settings.json` | Only the keys `spinnerVerbs`, `spinnerTipsOverride` and `companyAnnouncements` are written. |

`<config>/customize` survives uninstalling the plugin. Uninstalling does not turn anything off, so turn the parts off with `/customize:all` first if you want your old wording back.
