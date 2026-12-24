# claude-plugins

Claude Code spinner wording, output styles, `CLAUDE.md` snippets, character bars, tmux skins, a status bar, subject matter experts (SME), git auto mode, Telegram bots and dashcam videos. Nine plugins in one marketplace, all named `tovar-*`.

| Plugin | What it does |
|---|---|
| [tovar-customize](plugins/tovar-customize/README.md) | Spinner verbs, tips, startup lines, subagent names and snippets of your global `CLAUDE.md`. |
| [tovar-styles](plugins/tovar-styles/README.md) | Output styles, which change how Claude words answers. |
| [tovar-sidekick](plugins/tovar-sidekick/README.md) | Character bars that narrate each turn. |
| [tovar-tmux-skin](plugins/tovar-tmux-skin/README.md) | A tmux config and menu with skins. |
| [tovar-status-bar](plugins/tovar-status-bar/README.md) | A status line with usage limits, codegraph state and token use. |
| [tovar-sme](plugins/tovar-sme/README.md) | Subject matter experts (SME) teach while you decide, plan the run, and report how it went. |
| [tovar-git](plugins/tovar-git/README.md) | Git auto mode: branch, commit, PR and merge without questions, by the rules of your repo. |
| [tovar-telegram](plugins/tovar-telegram/README.md) | Make, maintain and manage Telegram bots for any project. |
| [tovar-dashcam](plugins/tovar-dashcam/README.md) | Dashcam clips to one video per drive, with live progress, colors and license plates. |

## Install

Needs `python3`.

```
claude plugin marketplace add to-var/claude-plugins
claude plugin install tovar-customize@tovar
claude plugin install tovar-styles@tovar
claude plugin install tovar-sidekick@tovar
claude plugin install tovar-tmux-skin@tovar
claude plugin install tovar-status-bar@tovar
claude plugin install tovar-sme@tovar
claude plugin install tovar-git@tovar
claude plugin install tovar-telegram@tovar
claude plugin install tovar-dashcam@tovar
```

Then restart Claude Code. Versions and what changed are in [CHANGELOG.md](CHANGELOG.md).

### Moving from the old names

Before version 1.0.0 the plugins had other names. An update does not move you over. Uninstall the old ones, then install the new ones above:

```
claude plugin uninstall customize@tovar answer-styles@tovar memory-snippets@tovar sidekick-summary@tovar tmux-skins@tovar status-bar@tovar architect-mode@tovar
```

Your saved sets, styles and snippets move from `<config>/customize` to `<config>/tovar-customize` the first time a tovar-customize command runs, with a backup. SME notes move from `<config>/architect-mode` to `<config>/tovar-sme` the first time you run `/tovar-sme:start`. Plugin options (the sidekick Bar and Narrate) start at their defaults: set them again in `/config`.

To work on the plugins from a local copy, use `claude plugin marketplace add <path to this repo>` as the first command instead.

## tovar-customize

You make and change your own items through skills. A small program writes the files and backs them up first, so you never edit settings by hand.

| Command | What you can do |
|---|---|
| `/tovar-customize:all` | One subject builds one set of UI text (spinner verbs, tips, startup lines, subagent names) and applies it with one undo. List, show, change, check, import, export and delete sets, or turn all four off. |
| `/tovar-customize:spinner` | Spinner verbs only: use a set, write your own, clear them or turn it off. |
| `/tovar-customize:tips` | The same for the spinner tips and their label. |
| `/tovar-customize:startup` | The same for the startup lines. |
| `/tovar-customize:agents` | The same for subagent names. |
| `/tovar-customize:undo` | See what is active. Restore a backup, also one made by `tovar-styles`. |
| `/tovar-customize:global-claudemd` | Snippets of your global `CLAUDE.md`: make, change, enable, disable, reorder, delete or list. |

It ships examples: the Pokemon, Movies, Videogames, Memes, Pop culture, Sitcoms and Super Smash Bros. sets. They are read-only. Copy one to make it yours ("start from an example"), then change your copy. A name you make hides an example with the same name.

Each of the four parts is chosen on its own, so you can mix sets. A part shows your custom content when it has some, else its set.

### Sub-agent names

When subagent names are on, each sub-agent Claude starts gets a name from that list, without repeats until every name was used. Needs `python3`, and a restart after changing the names.

## tovar-styles

An output style changes how Claude words its answers. Installing it installs `tovar-customize` too, which handles status and undo.

| Command | What you can do |
|---|---|
| `/tovar-styles:add` | Make a new output style. |
| `/tovar-styles:change` | Change, apply, delete or list your styles. |
| `/tovar-styles:off` | Turn the active style off. |

It ships the ELI5 style as a read-only example. Copy it to make it yours.

## Global CLAUDE.md snippets (tovar-customize)

Snippets are short pieces of your global `CLAUDE.md`, for example commit rules. The text of each enabled snippet is copied into one marked block, and the rest of the file is never touched. Use `/tovar-customize:global-claudemd`. It ships a plain-writing snippet as a read-only example.

## tovar-sidekick

A character above the prompt: their name, then a line in their own words, in their color. One random character serves each session: they greet you, think while Claude works, tell you about each turn and leave with a goodbye line at exit. A `/clear` picks a new one. Each running subagent gets a character of its own, shown on the bar and on its row in the agent list. Silent characters make their sounds, then think the summary on the next line.

| Setting in `/config` | What it does |
|---|---|
| Bar | Which bar shows: `auto` (the default: the bar named like your active set, else `smash-bros`), `smash-bros`, `legendary-birds`, `sitcoms` or `off`. |
| Narrate | The greeting and the narration after each turn. Costs one small Haiku call each. |

| Bar | Characters |
|---|---|
| `smash-bros` | Super Smash Bros fighters. |
| `legendary-birds` | Articuno, Zapdos and Moltres. |
| `sitcoms` | Sitcom characters. |

Some bars come as a pack with a set on the same subject, checked so the spinner verbs never repeat a bar character's thinking actions. For the full Super Smash Bros. pack, apply the `smash-bros` set with `/tovar-customize:all` and restart: with Bar on `auto`, its bar follows. The `sitcoms` set and bar are a pack too.

`/tovar-sidekick:narrate` recaps the whole session. Each character's voice, emoji and color live in their own profile file: edit it to change how they talk, then run `/reload-plugins` to apply it.

### Making a bar or a pack

Open Claude Code in this repo and ask for a bar ("make a Zelda bar") or a pack ("make a Zelda pack", a set and a matching bar, checked so the spinner verbs never repeat the bar). The `tovar-sidekick-add` and `tovar-pack-add` skills plan it with you and build it. By hand:

```
python3 tools/bars.py new zelda   # scaffold from tools/bar-template
# fill in plugins/tovar-sidekick/bars/zelda/roster.ts and one profile per character in characters/
python3 tools/bars.py check zelda                       # roster, profiles, checker, tests
python3 tools/bars.py overlap zelda zelda               # set verbs vs the bar
python3 tools/bars.py register clock "What it does"     # list another plugin
```

A new bar is only data, so it shares the one engine. Pick it with the Bar setting, then run `/reload-plugins`.

## tovar-tmux-skin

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

Run `/tovar-tmux-skin:add` to set it up or make a skin, `/tovar-tmux-skin:pick` to choose a **skin**, and `/tovar-tmux-skin:off` to remove it. `/tovar-tmux-skin:login` adds a tmux menu to every new terminal, local or over SSH, and brings sessions back after a reboot. A skin sets the colors, border, cursor and layout of the status bar and menu. A skin named like a set is picked when that set is active (the one your spinner verbs come from):

| Skin | Look |
|---|---|
| `videogames` | SNES RPG: blue window, white frame, gold highlight, `▶` cursor. |
| `smash-bros` | Black with gold, blue, pink and red, heavy frames. |
| `pokemon` | White rounded box, black text, red trim, arrow cursor. |
| `sitcoms` | Purple with a yellow frame highlight, rounded menu. |
| `zelda` | Dark stone, gold frame, green highlight, triforce cursor. |
| `street-fighter` | Arcade black, yellow and red, boxed buttons. |
| `movies`, `memes`, `pop-culture`, `default` | Palettes for the other example sets and a neutral fallback. |

Applying a skin saves your existing `~/.tmux.conf` first, in the plugin data folder and as `~/.tmux.conf.before-tmux-skins`, and `off` puts it back. If neither copy can be found, `off` leaves your config alone and says what to do. The menu files live in `~/.config/tmux/tmux-skins`. Your own tools file sits next to it and is never overwritten. For a set without a skin, ask for one ("make a skin for my Star Wars set"). Needs `python3` and `tmux` 3.2 or newer (for the popup).

```
python3 plugins/tovar-tmux-skin/scripts/tmux_skin.py tmux list                  # skins, the applied one and the set match
python3 plugins/tovar-tmux-skin/scripts/tmux_skin.py tmux apply --dry-run --data <folder>   # follow the active set, show the change
python3 plugins/tovar-tmux-skin/scripts/tmux_skin.py tmux create zelda2 --file draft.json --data <folder>
```

## tovar-status-bar

A status line with context and usage limits, codegraph state and exact token use per agent. Details are in [plugins/tovar-status-bar/README.md](plugins/tovar-status-bar/README.md).

## tovar-sme

Subject matter experts (SME) before you build: they teach while you decide, plan the run, and report plan against reality. Start with `/tovar-sme:start`.

Details are in [plugins/tovar-sme/README.md](plugins/tovar-sme/README.md).

## tovar-git

Git auto mode, a switch for one session. While it is on, Claude ships each finished task with no questions, and a warning stays under the prompt. Turn it on with `/tovar-git:auto on`.

Details are in [plugins/tovar-git/README.md](plugins/tovar-git/README.md).

## tovar-telegram

Telegram bots for any project and any language. The token stays out of the chat and the logs, and a new bot answers only the people you list.

| Command | What you can do |
|---|---|
| `/tovar-telegram:tailor` | Fit a new bot into a project, or add commands, files and buttons to one. |
| `/tovar-telegram:maintain` | Check and fix a bot: health, errors, webhook trouble, Bot API changes, a leaked token. |
| `/tovar-telegram:manage` | Name, commands menu, allowed users, webhook, deployment, logs, several bots. |

Details are in [plugins/tovar-telegram/README.md](plugins/tovar-telegram/README.md).

## tovar-dashcam

Dashcam clips to one video per drive, with a live progress pane. Needs `ffmpeg`.

| Command | What you can do |
|---|---|
| `/tovar-dashcam:sessions` | Join the clips of a card into drives, repair broken clips, clean the card when you ask. |
| `/tovar-dashcam:enhance` | Rich colors, brighter nights, or find and read license plates, on any video. |

Details are in [plugins/tovar-dashcam/README.md](plugins/tovar-dashcam/README.md).

## Desktop app

| Part | In the Claude desktop app |
|---|---|
| Bars, sub-agent names and the dashcam pane | Load in local Code sessions when the plugins are installed at the user level from the terminal (steps above). The app's own Add marketplace button cannot add a local-folder marketplace. |
| Cloud sessions | Do not run local plugins. |
| Spinner verbs, startup lines, tips | Not yet confirmed whether the app shows them. |
| Output styles and `CLAUDE.md` snippets | Shared files, so both the terminal and the app read them. |
