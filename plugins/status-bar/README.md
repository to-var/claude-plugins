# status-bar

A status line for Claude Code with usage limits, codegraph state and token use.

```
Context ━━━━━▶╌╌╌╌╌╌  42%
Usage   ━━▶╌╌╌│╌╌╌╌╌  18%  resets in 2h 10m
Weekly  ━━━━━━│━▶╌╌╌  71%  resets in 3d 4h  ahead of pace
codegraph: 135 indexed | 14 not indexed | 2 changed
tokens: main 84.2k | Banjo 51.5k | Explore 12.0k (running)
```

## Install

```
claude plugin marketplace add to-var/claude-plugins
claude plugin install status-bar@tovar
```

Then restart Claude Code. Terminal only.

## The bars

`▶` is the share used. `│` is how much time of the limit window has passed. When your use is past the time, the bar changes color and says `ahead of pace`. The context bar has no time mark, and changes color at 80%.

The colors follow your active set, with the same palettes as tmux-skins (the default palette when the set has none). They are read when a session starts and after each of your turns.

With fewer than five free rows, or under 64 columns, the three figures share one text row.

## The rows

| Part | Meaning |
|---|---|
| Context | Share of the context window used |
| Usage, Weekly | The five hour and seven day limits, with the time to reset. Hidden when Claude Code has no figure, for example before the first reply or without a subscription |
| indexed | Files in the [codegraph](https://github.com/colbymchenry/codegraph) index |
| not indexed | Files git tracks or would track, minus indexed ones. It includes file types codegraph cannot read |
| changed | Files waiting for the next index update. `up to date` when none |
| tokens | Per agent: input, output and cache writes. Cache reads are left out |

codegraph is optional. Without it the row says `codegraph: not installed` or `codegraph: not set up`. It is read when a session starts and after each of your turns.

## Limits

- Only exact figures. A single tool call has none, so tools are not listed.
- Model calls made by other mods are not counted.
- An agent's tokens appear when its turn ends.
- A resumed agent is not marked `(running)`.
- When rows or width run out, the context row comes first and extra agents become `+N more`.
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
claude plugin test plugins/status-bar
claude plugin validate plugins/status-bar
```

## License

MIT
