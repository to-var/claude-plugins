---
name: undo
description: Use when the user wants to see what customize has active, list customize backups, or undo a customize change by restoring a backup.
---

# customize status and undo

Every write of customize, answer-styles and memory-snippets makes a backup first, all on one timeline. This skill shows what is active and restores a backup.

Rules:

- Never edit `settings.json`, `CLAUDE.md`, output style files or the customize folder (`~/.claude/customize`) by hand, and never copy backup files yourself. Only call the commands below.
- Before restoring, run the command with `--dry-run`, show the change in plain words, and wait for a yes.

## Status

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" status
```

Shows each part (spinner, tips, startup, agent names) with its set or custom content, the active style, the enabled memory snippets and the folders customize uses. "changed outside customize" after a line means a file no longer holds what was written there. Writing that choice again replaces the edit, and the backup keeps it.

To change what is on instead of going back, use the skill of that thing: `/customize:all` (a whole set), `/customize:spinner`, `/customize:tips`, `/customize:startup`, `/customize:agent-names` (one part), `/answer-styles:manage` (output styles) or `/memory-snippets:manage` (`CLAUDE.md` snippets). The last two are separate plugins. If their command is missing, mention `claude plugin install answer-styles@tovar` or `claude plugin install memory-snippets@tovar`.

## Files of earlier versions

The first command after the update copies the sets, styles, snippets and backups of earlier versions into `~/.claude/customize`, renames the applied files, and leaves the old data folder as it was. It prints what it did on lines that start with `customize:`. Tell the user. `status` lists anything "not moved yet" with the reason. Help the user fix the named old file, then run `status` again, because every command tries again. One backup holds the renames, so `restore` can undo them.

## List backups

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" restore
```

Backups are listed newest first, each with the files it holds. Help the user pick by asking what they want to undo (the last set change, the last `CLAUDE.md` change) and match it to a backup by time and file. Applying a whole set made one backup, so one restore takes all four parts back.

## Restore

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" restore <backup-name> --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" restore <backup-name>
```

A restore puts back only what that change wrote (for example its keys in `settings.json`, or the block in `CLAUDE.md`), so later edits elsewhere stay. Files the warning lists are replaced as a whole. A restore also backs up the current files first, so it can be undone too. After a restore, run `status` and tell the user to restart Claude Code.
