# Changelog

Each plugin has its own version, set in its `.claude-plugin/plugin.json`. Entries are newest first, grouped by plugin. Versions follow [semantic versioning](https://semver.org). Releases are tagged `<plugin>-v<version>`, for example `tmux-skins-v2.0.0`.

History before this file is in `git log`.

## customize 3.0.0 (2026-11-28)

### Added
- `/customize:all` builds one set on one subject, applies all four parts with one backup, and turns them all off.
- A skill for each part: `/customize:spinner`, `/customize:tips`, `/customize:startup` and `/customize:agent-names`.
- Mixing: each part (spinner verbs, tips, startup lines, subagent names) can come from its own set.
- Custom overrides: a part can hold your own content, which wins over its set until you clear it.
- A status that says when a file was changed outside customize.

### Changed
- `tovar-core` is now `customize`. Install it once with `claude plugin install customize@tovar`. The commands are `/customize:all`, `/customize:spinner`, `/customize:tips`, `/customize:startup`, `/customize:agent-names` and `/customize:undo`.
- Themes are now called sets.
- Your files and the record of what is on live in `customize` inside your Claude config folder, in one master settings file.
- One time migration: the first command after the update copies your earlier sets, styles, snippets and backups there, and renames the applied files in one backup. The old data folder is left as it was.
- One undo timeline: every change of `customize`, `answer-styles` and `memory-snippets` is in the same list of backups. Undo puts back only what a change wrote, so later edits elsewhere stay.
- Export format: a set is saved and exported as one `set.json` file instead of three files. Folders in the old format can still be imported.
- Output styles moved to the `answer-styles` plugin and `CLAUDE.md` snippets to the `memory-snippets` plugin. Install the ones you use.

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

## status-bar 1.3.0 (2026-11-29)

### Added

- A first row with the model, folder, git branch, and the Python and Node versions when the project uses them, in the claude-hud colors.
- An emoji leads each group.
- Context and limit figures take traffic light colors: green, yellow, red.
- Commits ahead and behind, changed lines, the open pull request and the cache share.

## status-bar 1.2.0 (2026-11-29)

### Changed

- The progress bars and the colors are gone. Each group shows a bold label, its figure and an italic reset time in brackets, in your terminal's default colors.
- The status line no longer follows the colors of your set.
- A figure ends in `!` when a limit is ahead of pace, or the context is at 80% or more.
- `Weekly` is now `Weekly Usage`.
- A narrow terminal leaves the reset times out.

## status-bar 1.1.0 (2026-11-28)

### Changed

- The Context, Usage and Weekly bars now share one row, with shorter bars.
- The note after a limit is only the time to its reset. A limit ahead of pace shows by color.
- Each label and its bar or text make one group between two edges, and the figures are bold.
- The `smash-bros` set gives each group its own color, from the Super Smash Bros. Ultimate menu.
- When the row is wider than the terminal, the figures show without bars.

## status-bar 1.0.0 (2026-11-28)

### Added
- A status line with context use and the five hour and weekly limits with their reset times.
- A progress bar for each, with a time mark that shows if you spend faster than the limit window passes, in the colors of your active set.
- A codegraph row with indexed, not indexed and changed files.
- A token row for the main chat and each subagent.

## architect-mode 1.0.0 (2026-11-28)

### Added
- Jobs you pick for each run: `design-talk`, `audit`, `refactor` and `build`.
- Design talks: one teacher chat per topic, closed when you type `ok I got it`.
- One long plan before any change, and an aftermath table of what was done, changed, skipped or added.
- A pros and cons table before every suggestion or decision.
- Memory of what you learned, in `~/.claude/architect-mode/`. Old lessons can be copied there.

### Changed
- Architect mode is now an assistant that runs in your chat, only when you ask for it.
- Libraries: official MCP servers, plugins and docs come first.
- Removed the edit lock, the notes pane, the popup, both settings, the `/architect-off`, `/architect-status` and `/architect-notes` commands, and every agent except the new teacher.

## architect-mode 0.4.0 (2026-11-28)

### Added
- A notes pane with a coach review, decisions, patterns and file tree ideas, each with sources, and `/architect-notes`.
- Questions typed in the pane, answered by Sonnet, and a notes log per project.
- A planner on Opus and a builder on Sonnet. Every agent names its model.
- You decide first: the planner reviews your approach, and the lessons you pick carry over to other projects.

### Changed
- Renamed from `tovarchitect` and moved into this marketplace. The command is now `/architect-mode:architect`. Saved backlogs and framework rules do not move by themselves.
- Architect mode is offered for big work only. An edit no longer asks.

## tmux-skins 2.1.0 (2026-11-29)

### Changed

- The `smash-bros` skin takes the Super Smash Bros. Ultimate menu colors: gold accent, blue selection, pink headings.

## tmux-skins 2.0.0 (2026-11-28)

### Added
- Your own `~/.tmux.conf` is also saved as `~/.tmux.conf.before-tmux-skins`. `off` restores from the backup, or else from that file.

### Changed
- `tovar-shell` is now `tmux-skins`. Install it once with `claude plugin install tmux-skins@tovar`. The command is now `/tmux-skins:tmux`.
- The menu files live in `~/.config/tmux/tmux-skins`. A config applied by the earlier version keeps working until you apply again, and `off` removes both folders.
- Your own tools now go in `~/.config/tmux/tmux-skins-tools.json`. The earlier `tovar-tools.json` is still read while the new file does not exist, and is never deleted.
- The first command copies your skins, backups and record from the earlier data folder, without overwriting anything. The old folder is left as it was.
- The environment variable `TOVAR_STATE` is now `TMUX_SKINS_STATE`. The JSON output says `active_set` and `matches_set`.

### Fixed
- `off` no longer deletes `~/.tmux.conf` when your earlier config cannot be found, or when there is no record whether you had one. It says what to do instead.
- Your earlier config comes back exactly as it was, with its line endings and encoding.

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

## sidekick-summary 2.1.0 (2026-11-29)

### Changed

- The character above the prompt now sits in its own box.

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
