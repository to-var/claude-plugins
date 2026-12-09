---
name: agents
description: Use when the user wants to see, change, replace or turn off only the names Claude Code subagents get, from a saved set or with their own names. For a whole set use /tovar-customize:all.
---

# Subagent names

When this part is on, each subagent Claude starts gets a name from its list, without repeats until every name was used. It writes a names file and no key in `settings.json`. This part shows its custom content when it has some, else its set. With neither it is off. The other parts are not touched, except that the plugin tip with the display name of the names set is rewritten when tips are on.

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

First show what is on now (the `agent names` line):

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" status
```

To read the names the subagent namer uses (`set` is null for custom names):

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" agent-names active --json
```

It fails with "No agent names are active." when the part is off.

If the request is clear ("use the movies names"), go straight to that action. Else ask "What do you want to do?" with these options: Use a set, Write my own names, Drop my own names, Turn it off. Recommend the one that fits what is on now.

## Use a set

List the sets, and show one when the user wants to see it first:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" set list
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" set show <name>
```

Ask which set, then:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" agent-names use <name> --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" agent-names use <name>
```

This drops the custom names of this part. To make a new set, use `/tovar-customize:all`.

## Write custom content

1. Ask where the names should come from.
2. Write names of at most 20 characters, no repeats. Fictional characters or mascots only, no private people. Any number from 1 is fine, about 150 keeps repeats rare.
3. Show a sample and rewrite until the user says they are good.
4. Write a JSON list of text in the scratchpad directory (for example `agent-names.json`), then:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" agent-names custom --file <agent-names.json> --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" agent-names custom --file <agent-names.json>
```

Custom content wins over the set until it is cleared. To add to the names in use, put the old ones in the list too.

## Clear

Drops the custom content. The part goes back to its set, or turns off when it has none.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" agent-names clear --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" agent-names clear
```

## Off

Drops both the set and the custom content. Subagents keep their own names.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" agent-names off --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" agent-names off
```
