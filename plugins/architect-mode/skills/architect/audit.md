# Audit

Review an existing project and make a ranked to-do list. An audit changes no code.

1. Map the project: stack, folders, tests, linter.
2. Ask what to cover: all, some folders, or one area.
3. Check against the picked checklists. On a big project, take one area at a time and say what you did not read.
4. Write the backlog. Real harm (bug, data loss, security hole, broken project rule) goes to the top as `block`. The rest is `change`.
5. Ask which items to fix now. Plan them as a `refactor`, or `build` when behavior changes. With no pick, stop.

## Backlog

| # | Area | Finding | Verdict | Risk to fix | Status |
|---|---|---|---|---|---|

- Status is `open`, `done` or `skipped` with the user's reason.
- Read the old backlog first. Do not bring a `skipped` item back. Keep item numbers.
- Default order: security, tests, linter and format, folders, best practices.
- Cite `file:line` in each finding. Never copy a secret into the backlog.

## Where it lives

Default: `~/.claude/architect-mode/projects/<project-key>/backlog.md`. `<project-key>` is the project root path with every run of other characters than letters and numbers turned into `-`.

A project can set another place in its own instructions, for example its `CLAUDE.md`. Before you save security items inside the project, warn that git may publish them.
