# Changelog

Each plugin has its own version, set in its `.claude-plugin/plugin.json`. Entries are newest first, grouped by plugin. Versions follow [semantic versioning](https://semver.org). Releases are tagged `<plugin>-v<version>`, for example `tovar-shell-v1.0.0`.

History before this file is in `git log`.

## customize 3.0.0 (2026-11-28)

### Added
- Each part (spinner verbs, tips, startup lines, subagent names) can come from its own set or hold custom content.
- A status that says when a file was changed outside customize.

### Changed
- `tovar-core` is now `customize`. The commands are `/customize:all`, `/customize:spinner`, `/customize:tips`, `/customize:startup`, `/customize:agent-names` and `/customize:undo`.
- Output styles moved to the `answer-styles` plugin and `CLAUDE.md` snippets to the `memory-snippets` plugin. Install the ones you use.
- Themes are now called sets. Your files live in `customize` inside your Claude config folder.
- The first command after the update copies your earlier sets, styles, snippets and backups there, and renames the applied files in one backup. The old data folder is left as it was.
- Undo puts back only what a change wrote, so later edits elsewhere stay.

## answer-styles 1.0.0 (2026-11-28)

First release. Output styles used to be part of `tovar-core`.

### Added
- `/answer-styles:manage` to create, change, apply, turn off, delete and list output styles, with a preview and a backup before changes. Undo with `/customize:undo`.
- The ELI5 example style.

### Changed
- The command was `/tovar-core:styles`. Your saved styles and the applied one are kept. It needs `customize`, which is installed with it.

## memory-snippets 1.0.0 (2026-11-28)

First release. `CLAUDE.md` snippets used to be part of `tovar-core`.

### Added
- `/memory-snippets:manage` to create, change, enable, disable, reorder, delete and list snippets of your global `CLAUDE.md`, with a preview and a backup before changes. Undo with `/customize:undo`.
- The plain-writing example snippet.

### Changed
- The command was `/tovar-core:memory`. Your saved and enabled snippets are kept. It needs `customize`, which is installed with it.

## architect-mode 0.4.0 (2026-11-28)

### Added
- A notes pane with a coach review, decisions, patterns and file tree ideas, each with sources, and `/architect-notes`.
- Questions typed in the pane, answered by Sonnet, and a notes log per project.
- A planner on Opus and a builder on Sonnet. Every agent names its model.
- You decide first: the planner reviews your approach, and the lessons you pick carry over to other projects.

### Changed
- Renamed from `tovarchitect` and moved into this marketplace. The command is now `/architect-mode:architect`. Saved backlogs and framework rules do not move by themselves.
- Architect mode is offered for big work only. An edit no longer asks.

## tovar-shell 1.1.0 (2026-11-22)

### Added
- Sessions screen: tiles of every session with a miniature of its current window. Switch, create, rename and close (closing asks first).
- Layouts screen: a preview of each layout (side by side, stacked, big left, big top, tiled) drawn for your window's pane count. Apply one or rotate the panes.
- Tools screen: a scratch terminal, system monitor, disk space, system log and listening ports, each in a popup. Add your own in `~/.config/tmux/tovar-tools.json`.

### Changed
- The old Session screen is now called System, to tell it apart from Sessions.
- Windows tiles are narrower, so three fit across the popup.
- Closing the session you are in moves you to another session instead of leaving tmux.
- Windows and session tiles share one drawing routine. The main menu fits six items.

## tovar-shell 1.0.0 (2026-11-22)

First release.

### Added
- A tmux config with a clear active pane and a status bar that lights up on the prefix.
- A game-style menu on a second `Ctrl+b`: Windows and Panes as visual maps picked with the arrow keys, plus a Session screen.
- Skins that set colors, border, cursor and layout of the status bar and menu: `default`, `videogames`, `smash-bros`, `pokemon`, `zelda`, `street-fighter`, `movies`, `memes`, `pop-culture`.
- The skin follows the active tovar theme, including themes applied by the older `tovar-themes-*` plugins.
- `/tovar-shell:tmux` to apply, restyle, list, turn off and make skins. An existing `~/.tmux.conf` is saved first and `off` restores it.

## sidekick-summary 2.0.0 (2026-11-28)

### Changed
- Renamed from `tovar-mods`. The recap command is now `/sidekick-summary:narrate`. Install it once with `claude plugin install sidekick-summary@tovar`.

## tovar-mods 1.0.0 (2026-10-17)

First release.

### Added
- Character bars above the prompt: a character for what Claude is doing, then a narration of each turn in their own voice and color.
- The `smash-bros` and `legendary-birds` bars, and `/tovar-mods:narrate` for a session recap.

## tovar-core 2.2.0 (2026-10-17)

### Changed
- Renamed the plugin to `tovar-core`.

### Added
- Long ELI5 replies are chunked behind a continue question.

## architect-mode 0.1.0 (2026-11-27)

First release, as `tovarchitect`.

### Added
- A lead and an expert panel with `ok`, `change` and `block` verdicts.
- An edit lock with `strict` and `warn` modes, and `/architect-off`.
- An offer of architect mode on new code tasks, a status line and `/architect-status`.
- Refactor and audit runs with a project backlog.
- A framework expert and a librarian with a short rule index.
