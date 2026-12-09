---
name: add
description: Use when the user wants to create a new Claude Code output style (how Claude words its answers). To change, apply, delete or list styles use /tovar-styles:change, to turn the style off use /tovar-styles:off.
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

Make one new style. If the user named what they want, go straight to it. For any other change, point to /tovar-styles:change.

## Create

1. **Start point.** From scratch, or copy an example or one of your styles (`style create <new-name> --from <name>`, then "Change a style").
2. **Name.** Suggest a short name (lowercase letters, digits and hyphens) and a display name.
3. **Purpose.** Ask what the style is for (quick decisions, teaching, code review, a certain voice). Suggest 3 purposes.
4. **Voice.** Ask about tone, sentence length and vocabulary. Suggest 3 voices.
5. **Rules.** Ask for extra rules (formats, things to avoid, how to end an answer). Suggest 3 sets.
6. **Keep the coding instructions?** Recommended: yes (`keep-coding-instructions: true`), so Claude keeps its coding behaviour.
7. **Preview.** Show the whole style. Ask if anything should change and repeat until they say it is good.

Write the style as a Markdown file in the scratchpad directory (for example `draft.md`) in this shape:

```markdown
---
name: <Display name>
description: <one line, what it is for>
keep-coding-instructions: true
---

<the instructions, written to Claude in the second person or as plain rules>
```

Then run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/styles.py" style create <name> --file <draft.md>
```

If it prints problems, fix the draft and run it again. Then offer to apply it.

## Check

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/styles.py" style check
```

## Show

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/styles.py" style show <name>
```
