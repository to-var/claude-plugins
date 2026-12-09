# Refactor

New code shape, same behavior. These rules shape the plan and the run.

## Plan

1. Get the problem in the user's words: folders, best practices, linters, readability, security, testing.
2. Map who uses the affected code. A code search tool the project has (for example codegraph) is fine. None is required.
3. Say how the same behavior will be proven. Run the tests as a baseline. With no tests, offer to write them first as the first step. If the user says no, mark the work `unverified` and say so in every report.
4. Cut the work into small steps, each one testable on its own.

## Run

- Run the tests after each step. A failed test stops the run: show it and ask.
- A move or rename updates every import and reference.
- A delete needs proof that nothing uses the code. Show the search you ran.
- A security fix changes behavior on purpose. State each such change in the plan.
- Linter or formatter auto-fix is its own step with no logic changes.
- A messy spot outside the plan is only reported. Ask: now, later (backlog) or never.
