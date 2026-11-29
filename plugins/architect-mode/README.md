# architect-mode

A pre-building assistant for Claude Code. It teaches while you decide, plans the run, and reports plan against reality.

## Why

To learn design patterns and technical decisions while the work gets planned, without losing control or spending many tokens.

## Install

```
claude plugin marketplace add to-var/claude-plugins
claude plugin install architect-mode@tovar
```

Then restart Claude Code.

## Use

```
/architect-mode:architect add rate limits to the login route
```

1. You pick the jobs and the checklists.
2. Design talk, if you picked it.
3. You say how you would do it, or skip. Claude shows what is good and what is missing.
4. **PRE:** Claude writes one long plan and shows it.
5. You say go. Nothing changes before that.
6. **RUN:** same chat. Claude can leave the plan when it finds a better way, and writes down why.
7. **AFTERMATH:** a table of what was done, changed, skipped or added, with reasons.

At every suggestion or decision you get a table of options with pros and cons, then a question.

It runs only when you ask for it.

## Jobs

| Job | Does | Changes code |
|---|---|---|
| `design-talk` | Discusses stack, libraries, patterns and decisions | No |
| `audit` | Reviews the project and writes a ranked backlog | No |
| `refactor` | New shape, same behavior, tests as proof | Yes |
| `build` | New or changed behavior | Yes |

Checklists: design, craft, security, database, testing, performance, accessibility, framework.

## Design talk

Each topic gets its own `teacher` subagent (a helper chat), one at a time.

1. Type `/tasks`.
2. Open **Earlier in this session** (or the running row).
3. Select the teacher and press Enter.
4. Ask what you want. Type `ok I got it` to close the topic, or `skip`.
5. Go back to the main chat.

The main chat gets `user understood the concept: <topic>` and moves on. You can also say "got it" in the main chat. If you prefer, ask to talk in the main chat instead.

## Libraries

Official MCP servers and plugins from the library's team come first, then official docs. Claude suggests them and installs nothing without your yes.

## Memory

Saved in `~/.claude/architect-mode/` and read only by architect mode:

| Path | Holds |
|---|---|
| `learning.md` | One row per topic: level, last gap, date |
| `topics/` | Decisions, reasons and gaps |
| `frameworks/` | Short rules with links |
| `projects/` | Backlogs and run files |

Learnings save without asking. Claude shows each line, and you can edit or delete the files. Run files and backlogs can hold sensitive text about a project.

## Limits

- This is guidance, not a guard. Waiting for your go is an instruction to the model. Normal Claude Code permissions still apply.
- A teacher leaves the agent panel after each reply. `/tasks` brings it back.
- Each teacher turn also wakes the main chat for a short reply.

## Upgrade from 0.4.0

The edit lock, notes pane, popup, experts and the `/architect-off`, `/architect-status` and `/architect-notes` commands are gone. On the first run, Claude offers to copy old lessons, backlogs and framework rules into the new folder. Nothing is deleted.

## Develop

Run from the repository root:

```
python3 -m unittest discover -s tests
claude plugin validate plugins/architect-mode
```

## License

MIT
