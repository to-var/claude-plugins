---
name: login
description: Use when the user wants a tmux menu in every new terminal or SSH login (resume a session, new window, pane or session), wants tmux sessions to survive a reboot, or wants to turn that off. To change how tmux looks use /tovar-tmux-skin:pick.
---


# tmux in every terminal

Every new terminal (an SSH login, the console, or a terminal window) opens a menu: resume a running tmux session, open a window, a pane or a new session, or get a plain shell. On Linux with systemd, sessions are also saved every 5 minutes and brought back in the first terminal opened after a reboot. It works with or without a skin.

Rules:

- Never edit the block in the shell startup file or `~/.config/tmux/tmux-login` by hand. Only call the commands below.
- Before `on` or `off`, run it with `--dry-run`, show the change in plain words, and wait for a yes. `on` changes how the user logs in, so never turn it on as a side effect of something else.
- This machine may have no screen. Never open a GUI.

## Status

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tmux_login.py" --data "${CLAUDE_PLUGIN_DATA}" status
```

If the user gave no request, run it and offer the opposite: turn it on, or turn it off.

## Turn on

First look in the user's `~/.zshrc` or `~/.bashrc` for another line that starts tmux on login. If there is one, show it and ask to remove it, or two menus would open.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tmux_login.py" --data "${CLAUDE_PLUGIN_DATA}" on --dry-run
```

After a yes, run it again without `--dry-run`. It picks the file from the login shell; `--shell zsh` or `--shell bash` overrides that. Pass on every note it prints. Then tell the user:

- Keep this terminal open and test the menu from a second one.
- Detaching (`Ctrl+b d`) also closes the terminal or SSH connection. The session keeps running.
- `Esc` gives a plain shell. `ssh -t HOST NO_TMUX=1 zsh -l` skips the menu. `scp`, `rsync`, `ssh HOST command`, scripts, and the terminals inside VS Code and JetBrains never see it.
- After a reboot, windows, splits and folders come back, but most programs do not. A Claude pane comes back as a shell in its folder: `claude --continue` picks up the conversation.

Run `on` again after a plugin update to refresh the installed files.

## Turn off

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tmux_login.py" --data "${CLAUDE_PLUGIN_DATA}" off --dry-run
```

After a yes, run it without `--dry-run`. Running sessions keep running, and saved snapshots stay in `~/.local/share/tmux/resurrect`.
