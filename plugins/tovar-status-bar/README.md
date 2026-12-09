# tovar-status-bar

A status line for Claude Code with usage limits, codegraph state and token use.

```
🤖 [Sonnet 5.5] │ 📁 claude-plugins git:(main* ↑4) +120 -34 │ 🔀 PR #12 approved │ 🐍 3.11.15
🧠 [Context | 42%] ⚡ [Usage | 18% | 2h 10m] 📅 [Weekly Usage | 71% ! | 3d 4h]
🔍 [codegraph | 135 indexed | 14 not indexed | 2 changed]
🔢 [tokens | main 84.2k | Banjo 51.5k | Explore 12.0k (running)] 💾 [cache | 92%]
```

## Install

```
claude plugin marketplace add to-var/claude-plugins
claude plugin install tovar-status-bar@tovar
```

Then restart Claude Code. Terminal only.

## The project row

The model, the folder and the git branch, in the colors of the claude-hud status line. `*` means unsaved changes. `↑` and `↓` count commits ahead of and behind the server. `+` and `-` count unsaved changed lines in files git tracks. The open pull request of the branch shows with its review state, when the GitHub tool `gh` is installed and signed in. Python shows when git lists a `.py` file, `pyproject.toml` or `requirements.txt`, or a virtual environment is active. Node shows when git lists a `package.json` or `.nvmrc`. It is read when a session starts and after each of your turns.

## The groups

Each other row part is a group in brackets behind an emoji: a bold label and its figures, with dim brackets and colored figures. No set or theme changes them. The figures use traffic light colors, red being the worst:

| Figure | Green | Yellow | Red |
|---|---|---|---|
| Context | under 70% | from 70% | from 85% |
| Usage | under 70% | from 70% | from 90% |
| Weekly Usage | under 70% | from 70% | from 90% | The italic figure after a limit is the time to its reset.

A figure ends in `!` when a limit's use is past the share of its window's time that has passed, or when the context is at 80% or more.

When the usage row is wider than the terminal, the reset times are left out.

## The rows

| Part | Meaning |
|---|---|
| Context | Share of the context window used |
| Usage, Weekly Usage | The five hour and seven day limits, with the time to reset. Hidden when Claude Code has no figure, for example before the first reply or without a subscription |
| indexed | Files in the [codegraph](https://github.com/colbymchenry/codegraph) index |
| not indexed | Files git tracks or would track, minus indexed ones. It includes file types codegraph cannot read |
| changed | Files waiting for the next index update. `up to date` when none |
| cache | Share of the main conversation input read from the prompt cache, since the session started or `/clear` |
| tokens | Per agent: input, output and cache writes. Cache reads are left out |

codegraph is optional. Without it the row says `not installed` or `not set up`. It is read when a session starts and after each of your turns.

## Limits

- Only exact figures. A single tool call has none, so tools are not listed.
- Model calls made by other mods are not counted.
- An agent's tokens appear when its turn ends.
- A resumed agent is not marked `(running)`.
- Rows that do not fit are left out from the bottom. With one row only, the usage row shows. Extra agents become `+N more`.
- `/clear` empties the token list.

## Replacing claude-hud

Turn the old status line off, so only this one draws:

1. Copy `~/.claude/settings.json` somewhere safe.
2. Remove its `statusLine` entry.
3. Run `claude plugin disable claude-hud@claude-hud`.

To go back, restore the copy and run `claude plugin enable claude-hud@claude-hud`.

## Develop

Run from the repository root:

```
python3 -m unittest discover -s tests
claude plugin test plugins/tovar-status-bar
claude plugin validate plugins/tovar-status-bar
```

## License

MIT
