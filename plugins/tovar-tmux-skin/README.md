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
| `/tovar-tmux-skin:login` | Turn the menu in every new terminal on or off. |

## Terminal menu

Off until you turn it on, and separate from the skins. Every new terminal (zsh or bash; an SSH login, the console or a terminal window) then asks what to do: resume a session, open a window, a pane or a new session, or get a plain shell. Detaching also closes the terminal or SSH connection. `ssh -t HOST NO_TMUX=1 zsh -l` skips the menu, and `scp`, `rsync`, `ssh HOST command`, scripts, and the terminals inside VS Code and JetBrains never see it. With `fzf` installed the menu has arrow keys, without it it is a numbered list.

On Linux with systemd user services and `flock`, sessions are saved every 5 minutes and come back in the first terminal you open after a reboot: windows, splits and folders, not most running programs. Saving uses a bundled copy of [tmux-resurrect](https://github.com/tmux-plugins/tmux-resurrect) (MIT).

## Where your data lives

`<config>` is your Claude config folder (`~/.claude`, or `CLAUDE_CONFIG_DIR`).

| Place | What is there |
|---|---|
| `<config>/plugins/data/tovar-tmux-skin-tovar` (moved from `tmux-skins-tovar` on first run) | Your own skins, backups of your tmux config and the record of what is applied. |
| `~/.tmux.conf` | The applied config. |
| `~/.tmux.conf.before-tmux-skins` | A second copy of your own config. |
| `~/.config/tmux/tmux-skins` | The menu files. |
| `~/.config/tmux/tmux-skins-tools.json` | Your own tools for the menu. It is never deleted. |
| `~/.zshrc` or `~/.bashrc` | One marked block at the top, only with the login menu on. |
| `~/.config/tmux/tmux-login` | The login menu files. |
| `~/.config/systemd/user/tmux-state.*` | The timer that saves sessions. |
| `~/.local/share/tmux/resurrect` | Saved sessions. Turning the login menu off keeps them. |
| `<config>/tovar-customize` | Only read, to find your active set. |

Turn the skin and the login menu off before you uninstall. Uninstalling deletes the plugin data folder unless you use `--keep-data`. `<config>/tovar-customize` survives uninstalling.
