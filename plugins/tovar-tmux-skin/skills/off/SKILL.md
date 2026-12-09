---
name: off
description: Use when the user wants to remove the tovar-tmux-skin tmux config and its menu, and put their earlier tmux config back.
---


# tmux skin

tovar-tmux-skin writes a tmux config and a game-style menu (windows, panes, sessions and layouts shown as visual maps, plus a tools launcher). A **skin** sets the colors and the menu look. A skin named like a set (`smash-bros`, `pokemon`) is picked when that set is active, so the tmux look follows it.

Run every command as:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tmux_skin.py" --data "${CLAUDE_PLUGIN_DATA}"
```

Rules for every action:

- Never edit `~/.tmux.conf`, `~/.tmux.conf.before-tmux-skins`, `~/.config/tmux/tmux-skins` or the data folder by hand. Only call the commands below. The one exception is in "Turn off".
- Claude writes skin content itself. Never call `claude -p` or another model.
- Ask with AskUserQuestion, one step at a time. Put your suggestion first, marked "(Recommended)". The user can type their own answer with "Other".
- Before `apply` or `off`, run the command with `--dry-run`, show the change in plain words, and wait for a yes.
- This machine may have no screen. Never open a GUI. tmux runs in the terminal.

## Start

Turn it off. Nothing else.

## Turn off

Dry run, a yes, then:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tmux_skin.py" --data "${CLAUDE_PLUGIN_DATA}" tmux off
```

It puts the user's earlier `~/.tmux.conf` back (or removes the managed one when there was none) and deletes the menu folders. Tell the user to restart tmux (`tmux kill-server` ends every session, so let them choose when).

If it answers "Nothing was changed" because the earlier config cannot be found, show the whole message. Ask the user whether they had their own config before, and help them find it (a dotfiles folder, a system backup). If they find it, copy it to `~/.tmux.conf.before-tmux-skins` and run `off` again. Never delete or overwrite `~/.tmux.conf` yourself unless the user asks for exactly that after reading the message.
