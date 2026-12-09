---
name: tips
description: Use when the user wants to see, change, replace or turn off only the Claude Code spinner tips (the short tips shown under the spinner) and their label, from a saved set or with their own tips. For a whole set use /tovar-customize:all.
---

# Spinner tips

The tips Claude Code shows under the spinner, with a label in front (`spinnerTipsOverride` in `settings.json` and a tips file). This part shows its custom content when it has some, else its set. With neither it is off. The other parts are not touched.

Five tips that explain the plugin come first, customize adds them. One carries the display name of the subagent names set, else of the tips set, so changing the names set can rewrite the tips.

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

First show what is on now (the `tips` line):

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" status
```

If the request is clear ("use the movies tips"), go straight to that action. Else ask "What do you want to do?" with these options: Use a set, Write my own tips, Drop my own tips, Turn it off. Recommend the one that fits what is on now.

## Use a set

List the sets, and show one when the user wants to see it first:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" set list
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" set show <name>
```

Ask which set, then:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" tips use <name> --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" tips use <name>
```

This drops the custom tips and the custom label of this part. To make a new set, use `/tovar-customize:all`.

## Write custom content

1. Ask what the tips should be about, and the tone.
2. Suggest 3 labels of 1-2 words, one of them marked "(Recommended)". Keeping the label of the set is also a choice.
3. Write tips of at most 90 characters, no repeats. Any number from 1 is fine, 15 is a good amount. Do not write the plugin tips.
4. Show them and rewrite until the user says they are good.
5. Write a JSON file in the scratchpad directory (for example `tips.json`): `{"label": "My label", "items": ["..."]}`. Leave `label` out to keep the label of the set (without a set the label is "Tip"). Then:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" tips custom --file <tips.json> --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" tips custom --file <tips.json>
```

Custom content wins over the set until it is cleared. To add to the tips shown now, put the old ones in the list too.

## Clear

Drops the custom content. The part goes back to its set, or turns off when it has none.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" tips clear --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" tips clear
```

## Off

Drops both the set and the custom content, and puts back the value `settings.json` had before this part was turned on (or removes the key when it had none).

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" tips off --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" tips off
```
