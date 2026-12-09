---
name: pick
description: Use when the user wants to list the tmux skins or apply another one. To make a skin use /tovar-tmux-skin:add, to remove the config use /tovar-tmux-skin:off.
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

Show the skins first (List and status), then apply the one the user picks. If the user named a skin ("use the pokemon look"), go straight to Apply.

## List and status

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tmux_skin.py" --data "${CLAUDE_PLUGIN_DATA}" tmux list
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tmux_skin.py" --data "${CLAUDE_PLUGIN_DATA}" tmux status
```

`list` marks the skin that is applied (`*`) and the one that matches the active set (`~`). `status` says what is applied and what skin the active set suggests.

## Apply

1. Run `tmux status`. If a skin matches the active set, suggest it first ("Recommended"). Otherwise suggest `default`. Offer a few other skins from `tmux list`.
2. Dry run, and show the change in plain words:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tmux_skin.py" --data "${CLAUDE_PLUGIN_DATA}" tmux apply <skin> --dry-run
```

3. After a yes, run it again without `--dry-run`, adding `--reload` so a running tmux picks it up. Leave the skin name out to follow the active set.
4. If the user already had a `~/.tmux.conf`, say it was saved first (also as `~/.tmux.conf.before-tmux-skins`) and that `tmux off` brings it back.

Tell the user how it works: `Ctrl+b` is the normal prefix, and a second `Ctrl+b` opens the menu (Windows, Panes, Sessions, Layouts, Tools, System). Arrow keys move, `Enter` picks, `Esc` goes back. The Tools screen can also list the user's own commands (see below).

When the user applies a new set later, offer to apply the matching skin too.
