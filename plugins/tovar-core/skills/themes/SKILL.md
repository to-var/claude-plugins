---
name: themes
description: Use when the user wants to create, change, apply, mix, turn off, import, export, delete or list Claude Code sets (spinner verbs, startup lines, tips, subagent names), or to give one of those parts custom content.
---

# Sets and parts

Claude Code shows wording around your work in four parts: spinner verbs, spinner tips, startup lines and subagent names. A **set** holds all four. Each part is chosen on its own, so parts from different sets can be mixed. A part shows its custom content when it has some, else its set. With neither it is off.

| Part | Area word | What it writes |
|---|---|---|
| Spinner verbs | `spinner` | `spinnerVerbs` in `settings.json` |
| Spinner tips | `tips` | `spinnerTipsOverride` in `settings.json` and a tips file |
| Startup lines | `startup` | `companyAnnouncements` in `settings.json` |
| Subagent names | `agent-names` | a names file |

Always say "set" to the user.

Run every command as (this is `TOVAR` below):

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}"
```

Rules for every action:

- Never edit set files, `settings.json`, the customize folder or the tovar data folder by hand. Only call the commands below.
- Claude writes the content itself. Never call `claude -p` or another model.
- Ask with AskUserQuestion, one step at a time. Put your suggestion first, marked "(Recommended)". The user can type their own answer with "Other".
- Before `apply`, `use`, `custom`, `clear` or `off`, run the command with `--dry-run`, show the change in plain words, and wait for a yes.
- If the dry run says "changed outside customize", tell the user that their edit gets replaced, that the backup keeps it, and wait for a yes.
- After a real change, tell the user to restart Claude Code.

## Start

If the user gave no request, ask "What do you want to do?" with these options: Create a set, Change a set, Apply a whole set, Choose one part, Turn parts off, Import or export, Delete a set, List sets. If the request is clear ("make a Star Wars set"), go straight to that action.

## List

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" set list
```

`yours` are the user's own sets. `example` sets ship with tovar and are read-only. `*` marks the sets in use.

## Create

1. **Start point.** Ask: from scratch, or copy an example or one of your sets? For a copy, run `set create <new-name> --from <name>`, then use "Change a set" below.
2. **Topic.** Take it from the request. Ask only if it is unclear.
3. **Name.** Suggest a short name (lowercase letters, digits and hyphens, for example `star-wars`) and a display name ("Star Wars").
4. **Tips label.** Suggest 3 labels of 1-2 words in the set's voice.
5. **Spinner verbs.** Ask if the user has extra context (tone, sub-topic, things to include or avoid). Offer 3 style directions built from that context and from `verbs.md` in this folder. Write 40 verbs in the chosen direction.
6. **Startup lines.** Ask for extra context the same way. Write 20 lines. At least one invites the user to type a task.
7. **Tips.** Ask for extra context the same way. Write 15 fun facts about the subject.
8. **Names.** Ask for extra context the same way. Write about 150 subagent names.
9. **Preview.** Show 5 items from each list. Ask if anything should change. Rewrite what they ask for, and repeat until they say it is good.

Skip a context question when the user already gave that context.

Content rules:

| Key | Rule |
|---|---|
| `display` | The display name. |
| `tipsLabel` | The tips label. |
| `verbs` | Exactly 40. "-ing" phrases, at most 30 characters, about working (thinking, searching, building) in the set's voice. |
| `announcements` | Exactly 20 startup lines, at most 90 characters. |
| `tips` | Exactly 15 fun facts, at most 90 characters each. Do not write the plugin tips, tovar adds them. |
| `names` | At least 100, at most 20 characters each, no repeats. Fictional characters or mascots only, no private people. |

Prefer lines most fans would recognise over deep cuts.

Write the approved content as one JSON file with those six keys in the scratchpad directory (for example `draft.json`), then run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" set create <name> --file <draft.json>
```

If it prints problems, fix the draft and run it again until it saves. Then offer to apply it (see Apply a whole set).

If the `new-bar` skill is available (Claude Code is open in the tovar repo), also offer a matching character bar on the same subject. A bar shows characters above the prompt, so the new set's spinner verbs must not name those characters. The `new-pack` skill builds both together and checks that they do not repeat each other.

## Change a set

1. Read the set (it is in `data`):

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" set show <name> --json
```

2. If it is an example, first run `set create <new-name> --from <example>` and change the copy.
3. Ask what to change ("add 30 names", "make the verbs funnier", "new tips label"). Rewrite only that part. Keep the limits above.
4. Write the whole set (six keys, the tips without the 5 plugin tips) as a draft and run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" set update <name> --file <draft.json>
```

5. If the set is in use, say so and offer to use it again, so the change shows.

## Apply a whole set

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" all apply <name> --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" all apply <name>
```

All four parts come from the set, and their custom content is dropped. One backup covers them.

## Choose one part

`use` takes the part from a set and drops its custom content:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" spinner use <name>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" tips use <name>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" startup use <name>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" agent-names use <name>
```

The first five tips explain the plugin and carry the display name of the subagent names set, else of the tips set, so changing the names set can rewrite them.

## Custom content

When the user wants their own lines for one part, write a JSON file in the scratchpad directory: a list of text. For tips it can also be `{"label": "My label", "items": ["..."]}`. Any number from 1 is fine, with the same length limits as a set and no repeats.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" spinner custom --file <custom.json>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" tips custom --file <custom.json>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" startup custom --file <custom.json>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" agent-names custom --file <custom.json>
```

`clear` drops the custom content. The part goes back to its set, or turns off when it has none:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" spinner clear
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" tips clear
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" startup clear
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" agent-names clear
```

## Turn off

`off` drops both the set and the custom content of a part, and puts back the value `settings.json` had before the part was turned on (or removes the key when it had none):

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" spinner off
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" tips off
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" startup off
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" agent-names off
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" all off
```

Run the dry run first, show the change, and run the real command only after a yes. Every real run makes a backup. The user can undo with `/tovar-core:undo`.

## Import and export

To turn a Claude settings file, a set folder or a set draft into one of your sets:

1. Read it (the set is in `data`):

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" set read <source> --json
```

2. Fill any gap. A Claude settings file has no names, so write about 150 names with the user's context.
3. Write a draft and run `set create <name> --file <draft.json>`.

To export a set as a portable folder:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" set export <name> --to <folder>
```

## Active subagent names

To read the names the sub-agent namer uses (`set` is null for custom names):

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" agent-names active --json
```

It fails with "No agent names are active." when the part is off.

## Check

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" set check
```

Lists problems for every set. Fix each one and check again.

## Delete

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" set delete <name> --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tovar.py" --data "${CLAUDE_PLUGIN_DATA}" set delete <name>
```

Show what would go and wait for a yes before the real run. A set in use cannot be deleted: turn those parts off, or give them another set, first. Examples cannot be deleted. A delete makes a backup.
