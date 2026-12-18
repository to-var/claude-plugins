# tovar-tmux-skin

A clean tmux config and a game-style menu, in colors you pick.

## Install

Needs `python3` and `tmux` 3.2 or newer.

```
claude plugin marketplace add to-var/claude-plugins
claude plugin install tovar-tmux-skin@tovar
```

Then restart Claude Code.

## How it works

A **skin** sets the colors and the look of the status bar and menu. A skin named like your active set (see `customize`) is suggested first. Applying a skin writes `~/.tmux.conf`. In tmux, `Ctrl+b` is the normal prefix, and a second `Ctrl+b` opens the menu: windows, panes, sessions, layouts, tools and system. On a small screen, such as a phone over SSH, the menu fills the screen and uses a compact layout. The status bar sits at the bottom, with a nav bar on its first line: click or tap a button (Windows, Panes, Sessions, Layouts, Tools, System) to open the menu at that section, on a narrow screen, such as a phone, only the ☰ Menu button shows. The right of its second line shows CPU, RAM and disk use (`CPU: 5% | RAM: 19% | HDD: 67%`), refreshed every 10 seconds.

Your own `~/.tmux.conf` is saved first. Turning the skin off puts it back. If no saved copy can be found, your config is left alone and you are told what to do.

## Commands

| Command | What it does |
|---|---|
| `/tovar-tmux-skin:add` | Set up tmux, make a skin, add your own tools. |
| `/tovar-tmux-skin:pick` | List the skins and apply one. |
| `/tovar-tmux-skin:off` | Remove the config and put your earlier one back. |

## Where your data lives

`<config>` is your Claude config folder (`~/.claude`, or `CLAUDE_CONFIG_DIR`).

| Place | What is there |
|---|---|
| `<config>/plugins/data/tovar-tmux-skin-tovar` (moved from `tmux-skins-tovar` on first run) | Your own skins, backups of your tmux config and the record of what is applied. |
| `~/.tmux.conf` | The applied config. |
| `~/.tmux.conf.before-tmux-skins` | A second copy of your own config. |
| `~/.config/tmux/tmux-skins` | The menu files. |
| `~/.config/tmux/tmux-skins-tools.json` | Your own tools for the menu. It is never deleted. |
| `<config>/tovar-customize` | Only read, to find your active set. |

Turn the skin off before you uninstall. Uninstalling deletes the plugin data folder unless you use `--keep-data`. `<config>/tovar-customize` survives uninstalling.
