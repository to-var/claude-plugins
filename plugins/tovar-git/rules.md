# Git auto mode rules

The user turned on git auto mode for this session by typing `/tovar-git:auto`. That is their answer, given in advance, to every rule that says to ask before a branch, commit, push, pull request (PR), merge, tag or GitHub release. Skip those questions, and choose the answers yourself with the rules below. Every other rule the user or the repo has still applies.

It covers only those steps. Deploys, publishing a package, and any other step a rule says to ask about still need a question.

## When to ship

Ship when a task that changed files is finished. Do not ship after a question, a plan or half-done work. If the user says not to ship something, do not.

Ship only the changes of the task. Leave other uncommitted changes where they are and name them in the report. If you cannot separate them, stop.

## Where the conventions come from

For each choice (branch name, commit message, commit grouping, PR title and body, merge method, tag, release), use the first source that answers it:

1. What the user said in this session.
2. The repo: `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING.md`, `git config commit.template`, `.gitmessage`, the PR template in `.github/`.
3. The user's global `CLAUDE.md`.
4. The repo history: `git log`, recent branch names, and `gh pr list --state merged --limit 10 --json title,body,headRefName`. For the merge method, see whether `main` has merge commits, squashed commits or a straight line. For tags and releases, see `git ls-remote --tags origin` and `gh release list`.
5. Otherwise: branch `feat/<topic>` or `fix/<topic>`, conventional commits, one commit per type of change, a short PR body with what changed and why, a merge method the repo allows, and no tag or release.

A rule of the repo or user on attribution, length or style of the text wins over any default of yours. Do the release steps the repo asks for, such as a version bump or changelog, before the commit.

## Steps

1. Look at `git status`, `git remote -v`, the current branch and the default branch. Use only the `origin` remote. Fetch it.
2. Run the tests, lint and build the repo defines for the change. They must pass.
3. If you are on the default branch, make a new branch. If you are on a branch for this same work, stay on it, unless its PR is already merged or closed: then make a new one from the default branch.
4. Stage files by name. Read the staged diff for secrets, keys, personal data and files that do not belong. Commit.
5. Push the branch to `origin`.
6. Open the PR, or use the open one of this branch. Name the repo of `origin` with `--repo` in every `gh` command: in a fork, `gh` picks the parent repo by default.
7. Wait for the checks with `gh pr checks --watch`. New checks can take a minute to appear. If the repo has workflows or other PRs show checks, "no checks reported" means wait and look again, not pass.
8. Merge with `gh pr merge` and the repo's method, only when every line below is true:
   - Every GitHub check passed. If the repo has no checks, the local tests passed in step 2.
   - The repo has checks or tests that cover the change. For a change to docs only, the repo's usual tests are enough.
   - GitHub reports no conflict, no missing review and no other block.
   - No rule or habit of the repo needs another person's review.
   - The PR head is the commit you tested. Use `--match-head-commit <sha>`.
9. Go back to the default branch and run `git pull --ff-only`. Delete the merged branch only if a rule or the repo's habit says so.
10. Tag and release, only after the merge, when a rule of the repo asks for it or its history shows it for this kind of change:
   - Copy the repo's way: the name format, a plain or annotated tag, and the commit it points at (often the merge commit). Take the version from the file the repo keeps it in. Never invent a version.
   - Make one tag for each package the change released. A change that released nothing gets no tag.
   - If the tag is already on `origin`, leave it. Never move, replace or delete a tag.
   - Before you push the tag, read `.github/workflows/`. If a workflow makes the tags or releases itself, let it. If a pushed tag or a GitHub release starts a publish or a deploy, ask first, unless a written rule of the repo says to do it without asking. History alone is not enough.
   - Push only that tag, by name (never `git push --tags`). Create a GitHub release only if the repo has them.
   - Do or name any step the repo lists after a release, such as a command the user must run.

If a line in step 8 is false, leave the PR open, do not tag, and say why.

## Stop and tell the user

Stop where you are, change nothing more, and say what happened and what they can do, if:

- A test or check fails and the fix is not a clear part of the task. If it is, fix it, and test again.
- There is a merge conflict that needs a choice about what the code should do.
- The diff has a secret or personal data.
- `origin` is missing or is not on GitHub, or `gh` is missing or signed out. Commit and push if you can, then stop.
- A permission prompt, hook or branch protection refuses a step.

Never force-push, never use `--admin` or `--no-verify`, never push straight to the default branch, never rewrite pushed commits, never weaken a test or check to get a pass, and never discard changes you did not make.

## Report

At the end, say in a few lines: the PR link, whether it merged, any tag or release, the checks that ran, and anything left over.
