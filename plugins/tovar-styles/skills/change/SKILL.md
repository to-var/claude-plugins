---
name: change
description: Use when the user wants to change, apply, delete or list their Claude Code output styles. To make a new one use /tovar-styles:add, to turn the style off use /tovar-styles:off.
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

If the user gave no request, ask "What do you want to do?" with these options: Change a style, Apply a style, Delete a style, List styles. If the request is clear, go straight to that action.

## List

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/styles.py" style list
```

## Change a style

1. Run `style show <name>` and read the text. If it is an example, first run `style create <new-name> --from <example>`.
2. Ask what to change. Rewrite only that part.
3. Write the whole file as a draft and run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/styles.py" style update <name> --file <draft.md>
```

4. If the style is active, offer to apply it again.

## Apply

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/styles.py" style apply <name> --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/styles.py" style apply <name>
```

Run the dry run first, show the change, and run the real command only after a yes. Every real run makes a backup. The user can undo with `/tovar-customize:undo`. When the user picked another output style by hand, `off` leaves `settings.json` alone and only forgets the saved choice.

## Check

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/styles.py" style check
```

## Show

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/styles.py" style show <name>
```

## Delete

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/styles.py" style delete <name> --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/styles.py" style delete <name>
```

Show what would go and wait for a yes before the real run. An active style cannot be deleted: turn it off first. Examples cannot be deleted. A delete makes a backup.
