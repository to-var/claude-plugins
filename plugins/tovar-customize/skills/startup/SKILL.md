---
name: startup
description: Use when the user wants to see, change, replace or turn off only the Claude Code startup lines (the announcements shown when it starts), from a saved set or with their own lines. For a whole set use /tovar-customize:all.
---

# Startup lines

The lines Claude Code shows when it starts (`companyAnnouncements` in `settings.json`). This part shows its custom content when it has some, else its set. With neither it is off. The other parts are not touched.

Run every command as:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py"
```

Rules for every action:

- Never edit `settings.json`, set files or the tovar-customize folder (`~/.claude/tovar-customize`) by hand. Only call the commands below.
- Claude writes the content itself. Never call `claude -p` or another model.
- Ask with AskUserQuestion, one step at a time. Put your suggestion first, marked "(Recommended)". The user can type their own answer with "Other".
- Before `use`, `custom`, `clear` or `off`, run the command with `--dry-run`, show the change in plain words, and wait for a yes. Then run it without `--dry-run`.
- If the dry run says "changed outside tovar-customize", tell the user that their edit gets replaced, that the backup keeps it, and wait for a yes.
- After a real change, tell the user to restart Claude Code. They can undo with `/tovar-customize:undo`.

## Start

First show what is on now (the `startup` line):

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" status
```

If the request is clear ("use the movies startup lines"), go straight to that action. Else ask "What do you want to do?" with these options: Use a set, Write my own lines, Drop my own lines, Turn it off. Recommend the one that fits what is on now.

## Use a set

List the sets, and show one when the user wants to see it first:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" set list
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" set show <name>
```

Ask which set, then:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" startup use <name> --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" startup use <name>
```

This drops the custom lines of this part. To make a new set, use `/tovar-customize:all`.

## Write custom content

1. Ask what the lines should be about, and the tone.
2. Write lines of at most 90 characters, no repeats. Any number from 1 is fine, 20 is a good amount. At least one invites the user to type a task.
3. Show them and rewrite until the user says they are good.
4. Write a JSON list of text in the scratchpad directory (for example `startup.json`), then:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" startup custom --file <startup.json> --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" startup custom --file <startup.json>
```

Custom content wins over the set until it is cleared. To add to the lines shown now, put the old ones in the list too.

## Clear

Drops the custom content. The part goes back to its set, or turns off when it has none.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" startup clear --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" startup clear
```

## Off

Drops both the set and the custom content, and puts back the value `settings.json` had before this part was turned on (or removes the key when it had none).

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" startup off --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" startup off
```
