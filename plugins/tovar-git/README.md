# tovar-git

Git auto mode for Claude Code. While it is on, Claude ships each finished task with no questions: branch, commit, push, pull request (PR), merge, and the tag or release when the repo uses them.

A warning stays under the prompt while it is on:

```
🚨 🤖 [Git auto mode: ON] 🚀
```

## Install

```
claude plugin marketplace add to-var/claude-plugins
claude plugin install tovar-git@tovar
```

Then restart Claude Code. Needs `git` and the GitHub tool `gh`, signed in.

## Use

| Command | What it does |
|---|---|
| `/tovar-git:auto on` | Turns it on for this session. |
| `/tovar-git:auto off` | Turns it off. |
| `/tovar-git:auto` | Switches it. |
| `/tovar-git:auto status` | Says if it is on. |

Every session starts with it off. `/clear` and `/resume` turn it off too. Only you can turn it on: Claude cannot run the command.

## Which conventions it follows

The first source that answers wins:

1. What you say in the session.
2. The repo: `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING.md`, commit and PR templates.
3. Your global `CLAUDE.md`.
4. The repo history: branches, commits, PRs, merge method, tags and releases.

If your `CLAUDE.md` says to ask before a commit or push, add this line there, so the two rules never conflict:

```
Exception: skip these questions while git auto mode is on (`/tovar-git:auto`).
```

## When it merges

Only when every GitHub check passes. In a repo without checks, the local tests must pass. With no checks and no tests, or when a review is needed, the PR stays open and Claude tells you why.

It stops and tells you when a test fails that it cannot fix as part of the task, a conflict needs your choice, or the diff has a secret. It never force-pushes and never goes around branch protection.

## Tags and releases

After the merge, Claude tags or releases when a repo rule asks for it, or when the history shows it. It copies the repo's name format. A repo without tags gets none. It never moves or deletes a tag.

Deploys and package publishing still need your yes. That includes a tag that starts one through a GitHub workflow, unless a written repo rule says not to ask.

## Limits

- These are instructions to Claude, not a lock. For a hard limit, use branch protection on GitHub.
- Claude Code permission prompts still show. Auto mode does not change them.

The full rules are in [rules.md](rules.md).

## Develop

Run from the repository root:

```
python3 -m unittest discover -s tests
claude plugin test plugins/tovar-git
claude plugin validate plugins/tovar-git
```

## License

MIT
