---
name: undo
description: Use when the user wants to see what tovar has active, list tovar backups, or undo a tovar change by restoring a backup.
---

# tovar status and undo

Every tovar write makes a backup first. This skill shows what is active and restores a backup.

Rules:

- Never edit `settings.json`, `CLAUDE.md`, output style files, the customize folder or the tovar data folder by hand, and never copy backup files yourself. Only call the commands below.
- Before restoring, run the command with `--dry-run`, show the change in plain words, and wait for a yes.

## Status

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" status
```

Shows each part (spinner, tips, startup, agent names) with its set or custom content, the active style, the enabled memory snippets and the folders tovar uses. "changed outside customize" after a line means a file no longer holds what was written there. Writing that choice again replaces the edit, and the backup keeps it.

## List backups

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" restore
```

Backups are listed newest first, each with the files it holds. Help the user pick by asking what they want to undo (the last set change, the last `CLAUDE.md` change) and match it to a backup by time and file.

## Restore

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" restore <backup-name> --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" restore <backup-name>
```

A restore puts back only what that change wrote (for example its keys in `settings.json`, or the block in `CLAUDE.md`), so later edits elsewhere stay. Files the warning lists are replaced as a whole. A restore also backs up the current files first, so it can be undone too. After a restore, run `status` and tell the user to restart Claude Code.
