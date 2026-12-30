---
name: quick-task
description: Align on a small-scope change and write a self-contained task file.
disable-model-invocation: true
---

# Quick Task Session

For a change small enough to fit one vertical slice. Run a short interview, then
write `$PLAN_DIR/{slug}/task.md`.

> **Plan root:** `$PLAN_DIR` env var (defaults to `plan` if unset).

Interview the user relentlessly about every aspect of the task until you reach a
shared understanding.

Ask the questions one at a time, waiting for feedback on each question before
continuing. For each question, provide your recommended answers.

If a question can be answered by exploring the codebase, explore the codebase
instead.

## Scope of the interview

- The user-visible change in one or two sentences.
- Acceptance criteria (the checklist `implement` will work against).
- Where in the code this lives — file paths or component name.
- Riskiest behavior and how it will be tested (level + roughly what the test
  asserts).
- Anything explicitly out of scope that a reader might expect.

## Cross-reference with code

When the user states how something works, check whether the code agrees. If you
find a contradiction, surface it before writing the task.

## Output

1. Pick a short kebab-case `{slug}` that names the change.
2. Copy [template.md](./template.md) to `$PLAN_DIR/{slug}/task.md` and fill out
   each section.
3. Show the file to the user for approval. Iterate until approved.
