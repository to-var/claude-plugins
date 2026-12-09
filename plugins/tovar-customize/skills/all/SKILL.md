---
name: all
description: Use when the user wants to customize Claude Code on one subject ("make it Star Wars"), or to create, apply, change, list, show, check, import, export or delete a saved set (spinner verbs, startup lines, tips, subagent names), or turn all of them off.
---

# Sets

Claude Code shows wording around your work in four parts: spinner verbs, spinner tips, startup lines and subagent names. A **set** holds all four. Applying a set fills all four at once, with one backup, so one undo takes it all back.

To change a single part, mix parts from different sets or give a part custom content, use `/tovar-customize:spinner`, `/tovar-customize:tips`, `/tovar-customize:startup` or `/tovar-customize:agents`.

Run every command as:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py"
```

Rules for every action:

- Never edit set files, `settings.json` or the tovar-customize folder (`~/.claude/tovar-customize`) by hand. Only call the commands below.
- Claude writes the content itself. Never call `claude -p` or another model.
- Ask with AskUserQuestion, one step at a time. Put your suggestion first, marked "(Recommended)". The user can type their own answer with "Other".
- Before `apply`, `off` or `delete`, run the command with `--dry-run`, show the change in plain words, and wait for a yes.
- If the dry run says "changed outside tovar-customize", tell the user that their edit gets replaced, that the backup keeps it, and wait for a yes.
- After apply or off, tell the user to restart Claude Code. They can undo with `/tovar-customize:undo`.

## Start

What is on now:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" status
```

If the user gave a subject ("make it Star Wars"), go to "Create and apply". If the request is otherwise clear, go straight to that action. Else ask "What do you want to do?" with these options: Create a set, Apply a set, Change a set, Turn everything off, Import or export, Delete a set, List sets.

## List and show

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" set list
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" set show <name>
```

`yours` are the user's own sets. `example` sets ship with customize and are read-only. `*` marks the sets in use.

## Create and apply

One subject builds one set with all four parts, one preview, then one apply.

1. **Start point.** From scratch (Recommended for a new subject), or copy an example or one of your sets. For a copy, run this, then use "Change a set":

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" set create <new-name> --from <name>
```

2. **Subject.** Take it from the request. Ask only if it is unclear.
3. **Name.** Suggest a short name (lowercase letters, digits and hyphens, for example `star-wars`) and a display name ("Star Wars").
4. **Context.** Ask once for tone, sub-topics, and things to include or avoid. It may differ per part. Skip this when the user already said it.
5. **Tips label.** Suggest 3 labels of 1-2 words in the voice of the subject.
6. **Verb direction.** Read `${CLAUDE_PLUGIN_ROOT}/skills/spinner/verbs.md`. Offer 3 style directions built from the context and that file.
7. **Write all four parts** by the content rules below.
8. **One preview.** Show the name, the label and 5 items from each of the four lists. Ask if anything should change. Rewrite what they ask for, and repeat until they say it is good.
9. **Save.** Write the approved content as one JSON file with the six keys in the scratchpad directory (for example `draft.json`), then run this. If it prints problems, fix the draft and run it again until it saves.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" set create <name> --file <draft.json>
```

10. **Apply** it (see below). Do not apply the four parts one by one.

Content rules. Every list takes any number of items from 1. The numbers below are defaults.

| Key | Rule |
|---|---|
| `display` | The display name. |
| `tipsLabel` | The tips label. |
| `verbs` | 40 unless the user asks for another number. "-ing" phrases, at most 30 characters, about working (thinking, searching, building) in the voice of the subject. |
| `announcements` | 20 startup lines unless asked, at most 90 characters. At least one invites the user to type a task. |
| `tips` | 15 fun facts unless asked, about the subject, at most 90 characters each. Do not write the plugin tips, customize adds them. |
| `names` | About 150 unless asked (fewer names repeat more often), at most 20 characters each, no repeats. Fictional characters or mascots only, no private people. |

Prefer lines most fans would recognise over deep cuts.

If the `tovar-sidekick-add` skill is available (Claude Code is open in the tovar repo), also offer a matching character bar on the same subject. A bar shows characters above the prompt, so the new set's spinner verbs must not name those characters. The `tovar-pack-add` skill builds both together and checks that they do not repeat each other.

## Apply a set

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" all apply <name> --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" all apply <name>
```

All four parts come from the set, and any custom content is dropped, so say which parts had some. One command, one backup, one undo.

### After applying

A character bar that follows the active set (the `tovar-sidekick` Bar value `auto`) switches by itself after the restart. Do not send the user to `/config` for it.

Check whether tmux is installed:

```
command -v tmux
```

If it prints nothing, say nothing about tmux. If tmux is installed:

- When the `tovar-tmux-skin:add` skill is available, run it right away to apply the skin that matches the set. Do not ask first: applying a set includes the matching look. Tell the user what changed.
- When that skill is missing, mention that `claude plugin install tovar-tmux-skin@tovar` adds matching tmux looks.

Never read another plugin's files.

## Change a set

1. Read the set (it is in `data`):

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" set show <name> --json
```

2. An example is read-only: first run `set create <new-name> --from <example>` and change the copy.
3. Ask what to change ("add 30 names", "make the verbs funnier", "new tips label"). Rewrite only that part. Keep the limits above.
4. Write the whole set (six keys, the tips without the 5 plugin tips) as a draft and run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" set update <name> --file <draft.json>
```

5. If the set is in use, say so and offer to apply it again, so the change shows. When parts are mixed, offer the part skills for the parts that use it, so the others stay as they are.

## Turn everything off

All four parts turn off. Each `settings.json` key gets back the value it had before it was turned on, or is removed when it had none.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" all off --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" all off
```

## Import and export

To turn a Claude settings file, a set folder or a set draft into one of your sets:

1. Read it (the set is in `data`):

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" set read <source> --json
```

2. Fill any gap. A Claude settings file has no names, so write about 150 names with the user's context.
3. Write a draft and run `set create <name> --file <draft.json>`.

To export a set as a portable folder:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" set export <name> --to <folder>
```

## Check

Lists problems for every set. Fix each one and check again.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" set check
```

## Delete

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" set delete <name> --dry-run
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/customize.py" set delete <name>
```

Show what would go and wait for a yes before the real run. A set in use cannot be deleted: turn those parts off, or give them another set, first. Examples cannot be deleted. A delete makes a backup.
