# claude-plugins

Claude Code spinner wording, output styles, `CLAUDE.md` snippets, character bars, tmux skins, a status bar and architect mode. Seven plugins in one marketplace.

| Plugin | What it does |
|---|---|
| [customize](plugins/customize/README.md) | Spinner verbs, tips, startup lines and subagent names. |
| [answer-styles](plugins/answer-styles/README.md) | Output styles, which change how Claude words answers. |
| [memory-snippets](plugins/memory-snippets/README.md) | Snippets of your global `CLAUDE.md`. |
| [sidekick-summary](plugins/sidekick-summary/README.md) | Character bars that narrate each turn. |
| [tmux-skins](plugins/tmux-skins/README.md) | A tmux config and menu with skins. |
| [status-bar](plugins/status-bar/README.md) | A status line with usage limits, codegraph state and token use. |
| [architect-mode](plugins/architect-mode/README.md) | Teaches while you decide, plans the run, and reports how it went. |

## Install

Needs `python3`.

```
claude plugin marketplace add to-var/claude-plugins
claude plugin install customize@tovar
claude plugin install answer-styles@tovar
claude plugin install memory-snippets@tovar
claude plugin install sidekick-summary@tovar
claude plugin install tmux-skins@tovar
claude plugin install status-bar@tovar
claude plugin install architect-mode@tovar
```

Then restart Claude Code. Versions and what changed are in [CHANGELOG.md](CHANGELOG.md).

To work on the plugins from a local copy, use `claude plugin marketplace add <path to this repo>` as the first command instead.

## Upgrade from earlier names

| Old name | New name |
|---|---|
| `tovar-core` | `customize`, plus `answer-styles` and `memory-snippets` |
| `tovar-mods` | `sidekick-summary` |
| `tovar-shell` | `tmux-skins` |

Do not uninstall an old plugin before the new one has run once. Uninstalling can delete the old data folder, which the first run reads.

1. Update the marketplace.

```
claude plugin marketplace update tovar
```

2. Install each new name once, only for what you used.

```
claude plugin install customize@tovar
claude plugin install answer-styles@tovar
claude plugin install memory-snippets@tovar
claude plugin install sidekick-summary@tovar
claude plugin install tmux-skins@tovar
```

`answer-styles` and `memory-snippets` are new: output styles and `CLAUDE.md` snippets moved there from `tovar-core`.

3. Restart Claude Code, then run each new plugin once: `/customize:undo` for the status, and `/tmux-skins:tmux` for the status of tmux. The first run copies your earlier files. The old data folders are not changed.

## customize

You make and change your own items through skills. A small program writes the files and backs them up first, so you never edit settings by hand.

| Command | What you can do |
|---|---|
| `/customize:all` | One subject builds one set of UI text (spinner verbs, tips, startup lines, subagent names) and applies it with one undo. List, show, change, check, import, export and delete sets, or turn all four off. |
| `/customize:spinner` | Spinner verbs only: use a set, write your own, clear them or turn it off. |
| `/customize:tips` | The same for the spinner tips and their label. |
| `/customize:startup` | The same for the startup lines. |
| `/customize:agent-names` | The same for subagent names. |
| `/customize:undo` | See what is active. Restore a backup, also one made by `answer-styles` or `memory-snippets`. |

It ships examples: the Pokemon, Movies, Videogames, Memes, Pop culture and Super Smash Bros. sets. They are read-only. Copy one to make it yours ("start from an example"), then change your copy. A name you make hides an example with the same name.

Each of the four parts is chosen on its own, so you can mix sets. A part shows your custom content when it has some, else its set.

### Sub-agent names

When subagent names are on, each sub-agent Claude starts gets a name from that list, without repeats until every name was used. Needs `python3`, and a restart after changing the names.

## answer-styles

An output style changes how Claude words its answers. Installing it installs `customize` too, which handles status and undo.

| Command | What you can do |
|---|---|
| `/answer-styles:manage` | Make an output style, change, apply, turn off, delete or list. |

It ships the ELI5 style as a read-only example. Copy it to make it yours.

## memory-snippets

Snippets are short pieces of your global `CLAUDE.md`, for example commit rules. The text of each enabled snippet is copied into one marked block, and the rest of the file is never touched. Installing it installs `customize` too, which handles status and undo.

| Command | What you can do |
|---|---|
| `/memory-snippets:manage` | Make a snippet, change, enable, disable, reorder, delete or list. |

It ships a plain-writing snippet as a read-only example. Copy it to make it yours.

## sidekick-summary

Two lines above the prompt: a character for what Claude is doing (idle, working, a tool call failed), and after each turn a short narration in the character's own voice and color. Characters rotate in shuffled rounds, so nobody repeats until everyone has shown. Silent characters make their sounds, then think the summary on the next line.

| Setting in `/config` | What it does |
|---|---|
| Bar | Which bar shows: `smash-bros`, `legendary-birds` or off. |
| Narrate | Narration after each turn. Costs one small Haiku call per turn. |

| Bar | Characters |
|---|---|
| `smash-bros` | Super Smash Bros fighters: neutral when idle, heroes at work, villains after a failed tool call. |
| `legendary-birds` | Articuno idle, Zapdos working, Moltres after a failed tool call. |

Some bars come as a pack with a set on the same subject, checked so the spinner verbs never repeat a bar character's thinking actions. For the full Super Smash Bros. pack, apply the `smash-bros` set with `/customize:all` and pick the `smash-bros` bar.

`/sidekick-summary:narrate` recaps the whole session. Each character's voice, emoji and color live in their own profile file: edit it to change how they talk, then run `/reload-plugins` to apply it.

### Making a bar or a pack

Open Claude Code in this repo and ask for a bar ("make a Zelda bar") or a pack ("make a Zelda pack", a set and a matching bar, checked so the spinner verbs never repeat the bar). The `new-bar` and `new-pack` skills plan it with you and build it. By hand:

```
python3 tools/bars.py new zelda   # scaffold from tools/bar-template
# fill in plugins/sidekick-summary/bars/zelda/roster.ts and one profile per character in characters/
python3 tools/bars.py check zelda                       # roster, profiles, checker, tests
python3 tools/bars.py overlap zelda zelda               # set verbs vs the bar
python3 tools/bars.py register clock "What it does"     # list another plugin
```

A new bar is only data, so it shares the one engine. Pick it with the Bar setting, then run `/reload-plugins`.

## tmux-skins

Skins for tmux that can follow your active set: a clean config (clear active pane, status bar that lights up on the prefix) and a game-style menu.

`Ctrl+b` is the normal tmux prefix. A second `Ctrl+b` opens the menu, drawn in a popup:

| Screen | What you do |
|---|---|
| Windows | Tiles of every window, each with a miniature of its panes. Arrow keys pick one, `Enter` jumps to it, `n` new, `r` rename, `x` close. |
| Panes | The real layout of the current window. Arrow keys move to the neighbouring pane, `Enter` makes it active, `\|` and `-` split, `z` zoom, `x` close. |
| Sessions | Tiles of every session with a miniature of its current window. `Enter` switches, `n` new, `r` rename, `x` close (asks first). |
| Layouts | A preview of each layout for this window's panes: side by side, stacked, big left, big top, tiled. `Enter` applies it, `r` rotates the panes. |
| Tools | Scratch terminal, system monitor, disk space, system log and listening ports, each in a popup over your work. Add your own in `~/.config/tmux/tmux-skins-tools.json`. |
| System | Copy mode, reload config, send `Ctrl+b`, detach. |

Run `/tmux-skins:tmux` to apply a **skin**. A skin sets the colors, border, cursor and layout of the status bar and menu. A skin named like a set is picked when that set is active (the one your spinner verbs come from):

| Skin | Look |
|---|---|
| `videogames` | SNES RPG: blue window, white frame, gold highlight, `▶` cursor. |
| `smash-bros` | Black with gold, blue, pink and red, heavy frames. |
| `pokemon` | White rounded box, black text, red trim, arrow cursor. |
| `zelda` | Dark stone, gold frame, green highlight, triforce cursor. |
| `street-fighter` | Arcade black, yellow and red, boxed buttons. |
| `movies`, `memes`, `pop-culture`, `default` | Palettes for the other example sets and a neutral fallback. |

Applying a skin saves your existing `~/.tmux.conf` first, in the plugin data folder and as `~/.tmux.conf.before-tmux-skins`, and `off` puts it back. If neither copy can be found, `off` leaves your config alone and says what to do. The menu files live in `~/.config/tmux/tmux-skins`. Your own tools file sits next to it and is never overwritten. For a set without a skin, ask for one ("make a skin for my Star Wars set"). Needs `python3` and `tmux` 3.2 or newer (for the popup).

```
python3 plugins/tmux-skins/scripts/tmux_skins.py tmux list                  # skins, the applied one and the set match
python3 plugins/tmux-skins/scripts/tmux_skins.py tmux apply --dry-run --data <folder>   # follow the active set, show the change
python3 plugins/tmux-skins/scripts/tmux_skins.py tmux create zelda2 --file draft.json --data <folder>
```

## status-bar

A status line with context and usage limits, codegraph state and exact token use per agent. Details are in [plugins/status-bar/README.md](plugins/status-bar/README.md).

## architect-mode

A pre-building assistant: it teaches while you decide, plans the run, and reports plan against reality. Start it with `/architect-mode:architect`.

Details are in [plugins/architect-mode/README.md](plugins/architect-mode/README.md).

## Desktop app

| Part | In the Claude desktop app |
|---|---|
| Bars and sub-agent names | Load in local Code sessions when the plugins are installed at the user level from the terminal (steps above). The app's own Add marketplace button cannot add a local-folder marketplace. |
| Cloud sessions | Do not run local plugins. |
| Spinner verbs, startup lines, tips | Not yet confirmed whether the app shows them. |
| Output styles and `CLAUDE.md` snippets | Shared files, so both the terminal and the app read them. |
