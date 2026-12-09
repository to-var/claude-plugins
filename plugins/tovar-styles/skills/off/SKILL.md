---
name: off
description: Use when the user wants to turn off the Claude Code output style that tovar-styles applied.
---


# Output styles

An output style changes how Claude writes its answers. One style is active at a time. Applying it copies it to `~/.claude/output-styles/customize-<name>.md`.

Run every command as:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/styles.py"
```

Rules for every action:

- Never edit style files, `settings.json`, `~/.claude/output-styles` or the tovar-customize folder (`~/.claude/tovar-customize`) by hand. Only call the commands below.
- If a dry run says "changed outside tovar-customize", tell the user that their edit gets replaced, that the backup keeps it, and wait for a yes.
- Claude writes the style itself. Never call `claude -p` or another model.
- Ask with AskUserQuestion, one step at a time. Put your suggestion first, marked "(Recommended)". The user can type their own answer with "Other".
- Before `apply` or `off`, run the command with `--dry-run`, show the change in plain words, and wait for a yes.
- After apply or off, tell the user to restart Claude Code.
- Every real change makes a backup. The user can undo it with `/tovar-customize:undo`.

## Start

Turn the active style off. Nothing else.

## Turn off

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/styles.py" style off --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/styles.py" style off
```

Run the dry run first, show the change, and run the real command only after a yes. Every real run makes a backup. The user can undo with `/tovar-customize:undo`. When the user picked another output style by hand, `off` leaves `settings.json` alone and only forgets the saved choice.
