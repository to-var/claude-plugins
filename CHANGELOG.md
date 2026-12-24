# Changelog

Each plugin has its own version, set in its `.claude-plugin/plugin.json`. Entries are newest first, grouped by plugin. Versions follow [semantic versioning](https://semver.org). Releases are tagged `<plugin>-v<version>`, for example `tmux-skins-v0.0.1`.

## tovar-dashcam 1.0.0 (2026-12-24)

### Added

- `/tovar-dashcam:sessions`: joins the short clips of a dashcam card into one video per drive, straight from the card. It checks each length, repairs clips that broke when the camera lost power, and cleans the card only when you ask.
- `/tovar-dashcam:enhance`: `scenic` colors chosen by Claude from a few frames, `night` light, and `plates`, which merges many frames of a license plate and reads it. It always writes a new file.
- A live pane with progress bars, the current clip, warnings, pictures and finished files, in the terminal and the desktop app. `/dashcam` opens it again.

## tovar-git 1.0.0 (2026-12-22)

### Added

- `/tovar-git:auto`: git auto mode for one session. Claude branches, commits, pushes, opens the PR and merges each finished task without questions, by the rules of your repo, your `CLAUDE.md` or the repo history. It merges only when checks or tests pass.
- After the merge it also makes the tag or GitHub release, when a repo rule or the repo history calls for one. Deploys and package publishing still ask.
- A warning under the prompt while it is on: `🚨 🤖 [Git auto mode: ON] 🚀`.

## tovar-telegram 1.0.0 (2026-12-20)

### Added

- New plugin for Telegram bots in any project and language. `/tovar-telegram:tailor` makes a bot, `/tovar-telegram:maintain` checks and fixes one, `/tovar-telegram:manage` handles its settings, users, webhook and deployment.
- A helper script for health checks and settings. It hides the token and previews every change until `--yes`.
- A small example bot with tests against a fake Telegram.
- An interface guide: which Telegram control fits which job, rules for a smooth feel, and links to the official pages. `tailor` plans the screens with you before it writes code.
- A checklist of Telegram's own best practices, with sources: commands, buttons, groups, sending, user data and Mini Apps.
- A second example bot with settings, pages, a delete that asks first, and answers that appear while they are made.
- The helper sets the commands menu and texts per language, the commands menu per user, and the menu button.

## tovar-customize 1.0.0 (2026-12-08)

### Changed

- Renamed from `customize`. Commands are now `/tovar-customize:all`, `:spinner`, `:tips`, `:startup`, `:agents` (was `:agent-names`) and `:undo`. Uninstall `customize@tovar` and install `tovar-customize@tovar`.
- The `memory-snippets` plugin is now part of this one, as `/tovar-customize:global-claudemd`.
- Your data moves from `<config>/customize` to `<config>/tovar-customize` the first time a command runs, with a backup copy. A `tipsFile` setting that pointed into the old folder is updated.

## tovar-styles 1.0.0 (2026-12-08)

### Changed

- Renamed from `answer-styles`. `/answer-styles:manage` is split into `/tovar-styles:add` (make a style), `/tovar-styles:change` (change, apply, delete, list) and `/tovar-styles:off`.
- Depends on `tovar-customize`.

## tovar-sidekick 1.0.0 (2026-12-08)

### Changed

- Renamed from `sidekick-summary`. The commands are now `/tovar-sidekick:pick` and `/tovar-sidekick:narrate`.
- Reads the active set from `<config>/tovar-customize`, or the old `<config>/customize` folder.

## tovar-tmux-skin 1.4.0 (2026-12-22)

### Added

- `/tovar-tmux-skin:login`: a menu in every new terminal (SSH login, console or terminal window) to resume a tmux session, or open a window, a pane or a new session. It is off until you turn it on, works in zsh and bash, and does not depend on a skin.
- With the login menu on, Linux with systemd also saves your sessions every 5 minutes and brings them back in the first terminal you open after a reboot (windows, splits and folders, not most running programs). It uses a bundled copy of tmux-resurrect.

## tovar-tmux-skin 1.3.2 (2026-12-18)

### Changed

- The nav bar and the status bar are back at the bottom, as two lines. The top of each pane keeps its title line.

## tovar-tmux-skin 1.3.1 (2026-12-18)

### Changed

- On a narrow screen, such as a phone, the nav bar shows only the ☰ Menu button. Wider screens keep the full section labels.

## tovar-tmux-skin 1.3.0 (2026-12-18)

### Added

- A nav bar at the very top of tmux. Click or tap Windows, Panes, Sessions, Layouts, Tools or System to open the menu at that section. Narrow screens get short labels.

### Changed

- The status bar now sits at the top, under the nav bar.

## tovar-tmux-skin 1.2.0 (2026-12-18)

### Added

- The status bar shows CPU, RAM and disk use (`CPU: 5% | RAM: 19% | HDD: 67%`), refreshed every 10 seconds.

### Changed

- The status bar no longer shows the "Ctrl+b Ctrl+b: menu" hint or the clock, so it fits on phone screens. The key help still shows while the prefix is held.

## tovar-tmux-skin 1.1.0 (2026-12-18)

### Added

- A compact menu layout for narrow screens, such as a phone over SSH: choices fit the width, tiles show two to a row and key hints fit on one line.

### Fixed

- The menu no longer fails with "open.sh returned 1" on screens smaller than 84x28. The popup shrinks to fit. Apply your skin again with `/tovar-tmux-skin:pick` to get the fix.

## tovar-tmux-skin 1.0.0 (2026-12-08)

### Changed

- Renamed from `tmux-skins`. `/tmux-skins:tmux` is split into `/tovar-tmux-skin:add` (set up, make a skin, add tools), `/tovar-tmux-skin:pick` (list and apply) and `/tovar-tmux-skin:off`.
- Your own skins and saved tmux config move from the old plugin data folder on first run.

## tovar-status-bar 1.0.0 (2026-12-08)

### Changed

- Renamed from `status-bar`. Uninstall `status-bar@tovar` and install `tovar-status-bar@tovar`.

## tovar-sme 1.0.0 (2026-12-08)

### Changed

- Renamed from `architect-mode`, and "architect" is now "subject matter experts" (SME). Start it with `/tovar-sme:start`.
- Your notes move from `<config>/architect-mode` to `<config>/tovar-sme` the first time it runs.

## customize 0.4.0 (2026-11-29)

### Changed
- The `sitcoms` set no longer has Modern Family spinner verbs, startup lines, tips or subagent names.

## customize 0.3.0 (2026-11-29)

### Changed
- Applying a set now applies the matching tmux skin without asking, when tmux is installed.
- A character bar on `auto` follows the set, so there is nothing to pick in `/config`.

## customize 0.2.0 (2026-11-29)

### Added
- A `sitcoms` example set: 100 spinner verbs, 50 startup lines, 100 tips and sitcom character names.

## customize 0.1.0 (2026-11-29)

### Changed
- A set can now have any number of spinner verbs, startup lines, tips and subagent names, from 1 up. Line lengths keep their maximum.

## customize 0.0.1 (2026-11-29)

### Added
- First release. Personalize Claude Code with sets of spinner verbs, tips, startup lines and subagent names, all managed through skills. Ships examples, your own items live in the customize folder of your Claude config.

## answer-styles 0.1.0 (2026-11-29)

### Changed
- A set can now have any number of spinner verbs, startup lines, tips and subagent names, from 1 up. Line lengths keep their maximum.

## answer-styles 0.0.1 (2026-11-29)

### Added
- First release. Make, change and apply output styles (how Claude words its answers) through a skill. Installs customize too.

## memory-snippets 0.1.0 (2026-11-29)

### Changed
- A set can now have any number of spinner verbs, startup lines, tips and subagent names, from 1 up. Line lengths keep their maximum.

## memory-snippets 0.0.1 (2026-11-29)

### Added
- First release. Keep your global CLAUDE.md as snippets you enable, disable and reorder through a skill. Installs customize too.

## sidekick-summary 1.0.0 (2026-12-08)

### Changed

- The commands are renamed so they share a prefix: `/narrate` is now `/sidekick-narrate`, and `/pick` is now `/sidekick-pick`. Type `/sidekick` to see both. The old names no longer work.
- The docs used to say `/sidekick-summary:narrate` and `/sidekick-summary:pick`. Those names never worked, and the docs now give the real ones.

### Fixed

- `/sidekick-pick` no longer starts a narration of its own output.

## sidekick-summary 0.5.0 (2026-12-08)

### Added

- `/pick` changes the character mid-session. With no name it opens a list of the bar's series, then the characters of the series you pick. With a name (`/pick chandler`) it switches at once. The new character greets you when Narrate is on.

## sidekick-summary 0.4.0 (2026-12-08)

### Changed

- While Claude works, the character now sums up your request in one sentence, in their own voice, in place of the fixed "while the work gets done" line. The old line shows only until the sum-up arrives, or when Narrate is off.
- Subagents get characters from the same series as the main character, when the bar has others from it.
- `tools/bars.py check` now requires a `Series` line in every profile, so new bars get both features.

## sidekick-summary 0.3.0 (2026-11-29)

### Changed
- The `sitcoms` bar no longer has Phil and Claire (Modern Family). It now has 22 characters.

## sidekick-summary 0.2.0 (2026-11-29)

### Added
- Bar value `auto`, the new default: the bar named like your active set shows, else `smash-bros`.
- A greeting when a session starts and a goodbye line when it ends.
- Each running subagent gets a character of its own, on the bar and on its row.

### Changed
- One character now serves the whole session, in place of a new one at each state change.
- The bar shows the character's name, then a line in their own words about what they are doing or what happened.
- If you picked a bar before, choose `auto` in `/config` to follow your set.

## sidekick-summary 0.1.0 (2026-11-29)

### Added
- A `sitcoms` bar with 24 sitcom characters, 8 for each state.

## sidekick-summary 0.0.1 (2026-11-29)

### Added
- First release. Character bars above the prompt: a character for what Claude is doing, then a narration of each turn in their own voice and color.

## tmux-skins 0.1.0 (2026-11-29)

### Added
- A `sitcoms` skin, picked when the `sitcoms` set is active.

## tmux-skins 0.0.1 (2026-11-29)

### Added
- First release. Skins for tmux: a clean config and a game-style menu whose colors and look can follow your active set.

## status-bar 0.0.1 (2026-11-29)

### Added
- First release. A status line with context and usage limits, codegraph state and exact token use per agent.

## architect-mode 0.0.1 (2026-11-29)

### Added
- First release. A pre-building assistant: it teaches while you decide, plans the run, and reports plan against reality.
