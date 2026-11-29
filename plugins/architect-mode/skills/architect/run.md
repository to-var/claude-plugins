# Plan, run, aftermath

## PRE: one extended prompt

Write one prompt that a fresh chat could follow: goal, decisions and why, numbered steps in job order (design-talk results, audit, refactor, build), files per step, how to verify each step, risks.

Save it to `~/.claude/architect-mode/projects/<project-key>/runs/<date>-<slug>.md` (project key: the project root path with every run of other characters than letters and numbers turned into `-`):

```
# <task>
## PRE
## Steps          | # | step | status | note |
## Deviations     one line each: step, what changed, why
## Aftermath
```

Show the plan, then ask: go, change, or stop. Change nothing in the project before the user says go.

## RUN

- Same chat, no subagents unless the user asked for them.
- The plan is a map, not a cage. Take a better way when you find one.
- Write each deviation and its reason into the run file when it happens, not at the end.
- Ask first, with a table, before a change of goal or a delete the plan does not list.
- Update each step's status as you finish it.
- To resume after a restart or a compacted chat: open the newest run file, trust its steps and the project's git state, and continue at the first step without a status.

## AFTERMATH

Show a table of every plan step and every addition:

| Plan item | Result | Reason |
|---|---|---|

- Result is `done`, `changed`, `skipped` or `added`. Give a reason for all but `done`.
- End with the count, for example "7 of 9 as planned", and what is not verified.
- Be honest: a step without proof is not `done`.
- Save it in the run file, then save the lessons (memory file).
