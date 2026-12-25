---
name: implement-all
description: Implement every task in a decomposed plan, building and babysitting a PR stack, orchestrating via subagents
argument-hint: <plan-slug-or-tasks-dir>
disable-model-invocation: true
model: sonnet
effort: high
---

Implement an entire decomposed plan end-to-end: walk its tasks in dependency
order, implement each via the `implement` skill, open one PR per task as a
**stack**, and babysit each PR to mergeable. This is a long-running flow.

> **Plan root:** `$PLAN_DIR` env var (defaults to `plan` if unset). Tasks live
> under `$PLAN_DIR/{slug}/tasks/{NN}-{name}.md`, numbered in dependency order by
> `decompose`.

## You are an orchestrator. Delegate everything.

The main agent (you) is a coordinator only. Your context window must stay clean
for the whole run. Therefore:

- **Never** edit code, run TDD, read a diff, read CI logs, read full task
  bodies, or run any command that changes the repo or PRs yourself.
- **Every** unit of work goes to a fresh subagent (Agent tool, `general-purpose`
  unless noted): enumeration, each task's implementation, each VCS operation,
  each babysit, each rebase. Subagents return a **compact summary** (a few lines
  / a small object) - never paste their diffs or logs back into your context.
- You hold only the **ledger** (below) plus the current step. When in doubt
  about state, re-read the ledger file rather than recalling from context.

Give each subagent the absolute path to the skill file to read directly.
Below, `{skills}` is the folder that holds this skill's folder. Take it from
where you read this file, because it isn't always `~/.agents/skills` (Codex
cloud reads skills from the dotfiles clone under `/workspace`). VCS subagents
read `{skills}/vcs/SKILL.md` plus the assigned workflow under
`{skills}/vcs/ops/`. They execute that step themselves.

## Serialization (critical)

All subagents share the working copy. Concurrent writes can corrupt it.

- **At most one repo-mutating subagent runs at a time.** Implementation,
  positioning, new-pr, fix/babysit, and rebase are all serial. Do **not**
  background them (`run_in_background`) and do not fan them out with `parallel`.
- Only read-only enumeration (an `Explore` subagent reading task files) may run
  freely.

Babysit's done condition is **mergeable**, not merged - it returns once CI is
green and conflicts are cleared even while human approval is pending. So serial
execution still progresses. It never blocks waiting for a human to click merge.

## The ledger

Single source of truth, survives context summarization. Path:
`$PLAN_DIR/{slug}/.implement-all.md`. Create it after enumeration. Update it
after every subagent returns. Schema:

```md
# implement-all: {slug}

slug: {slug} · plan_dir: {abs path} · trunk: {branch}

| # | task file | blocked by | base      | head      | PR  | status    |
| - | --------- | ---------- | --------- | --------- | --- | --------- |
| 1 | 01-foo.md | -          | trunk     | eng-1-foo | url | mergeable |
| 2 | 02-bar.md | 01-foo     | eng-1-foo | eng-2-bar | url | pr-open   |
| 3 | 03-baz.md | -          | trunk     | -         | -   | pending   |
```

`status` ∈ `pending` → `implemented` → `pr-open` → `mergeable`, plus
`paused({why})` and `blocked({why})`. `base`/`head`/`PR` fill in as they're
created.

## Process

### 0. Resolve inputs & enumerate (read-only subagent)

Resolve the slug/tasks dir from the argument and `$PLAN_DIR`. Then spawn one
`Explore` subagent to enumerate - keeps every task body out of your context:

> Read `{tasks_dir}/*.md` (numbered task files) in order. For each, return: the
> filename, its one-line title, and the task names under its `Blocked by`
> section (empty if none). Also report whether the dependency graph is acyclic
> and whether every named blocker exists as a file. Return a compact table only,
> no task bodies.

Validate: graph acyclic, every blocker present. If not → stop and send the user
back to `decompose`. Have the subagent resolve trunk once per
`{skills}/vcs/ops/basics.md#inspect`. Write the ledger with all
tasks `pending`. The `head` column holds each PR's branch name. Treat the
old `bookmark` column as `head` when resuming.

**Resuming:** if the ledger already exists, read it and skip any task already at
`pr-open`/`mergeable`. Resume at the first incomplete row.

### 1. Build the stack (serial, one task at a time)

For each `pending` task in ledger order:

**Compute the base.** Use the head of the highest-numbered built blocker.
Independent tasks start from trunk. If the blockers don't form a chain,
stop and ask the user which parent to use.

**1a. Position** (VCS subagent)

> Follow `{skills}/vcs/ops/implement-all.md#position` for `{base}`.
> Confirm the starting point in one line.

**1b. Implement** (implementation subagent, **model opus**)

> Implement the single task at `{abs task path}` by following
> `{skills}/implement/SKILL.md` exactly (TDD, write `.task-reference`,
> tick acceptance criteria, run quality gates). Don't run VCS or GitHub
> commands. Leave the finished edits in the working copy. Report done or
> kicked back with the trigger and reason. No diffs.

The implement skill's interactive "agree the plan with the user" step: the
subagent surfaces its plan back to you. Relay it to the user and pass their
answer back via `SendMessage`. Don't approve plans on the user's behalf.

If the subagent **kicks back** (blocker incomplete, design contradiction,
glossary gap, wrong-shaped task - see the implement skill's _Stop and kick back
when_) → set the row `blocked({reason})`, **stop the whole flow**, surface, and
let the user decide. Don't auto-fix or skip ahead.

Mark the row `implemented`.

**1c. Open the PR** (VCS subagent)

> Follow `{skills}/vcs/ops/implement-all.md#publish` and
> `{skills}/vcs/ops/new-pr.md` for the edits on `{base}`.
> Return only the new head name and PR URL.

Record `base`, `head`, `PR` and set the row to `pr-open`. Move to the next task.

Once every PR is open, delegate one VCS subagent to check the final order
and refresh stack descriptions per `{skills}/vcs/ops/stack.md`.
Report the PR URLs bottom to top before babysitting.

### 2. Babysit the stack (serial, bottom-up)

Walk PRs from the stack **bottom** (trunk-based) upward. For each:

**2a. Babysit** (VCS subagent)

> Follow `{skills}/vcs/ops/babysit-pr.md` for PR `{url}` (head
> `{head}`). Record its tip before starting. Return only the status
> (`mergeable`, `waiting-on-reviewer`, `paused({question})` or
> `stopped({reason})`), whether you pushed and the old tip if it moved.

- `mergeable` / `waiting-on-reviewer` → set row `mergeable`. Continue upward.
- `paused` / `stopped` → set row `paused({why})`, surface the question/reason,
  and **stop** (resume later from the ledger once the user answers, relaying via
  `SendMessage`).

**2b. Restack if the base moved.** If 2a pushed, delegate one VCS subagent.

> Follow `{skills}/vcs/ops/implement-all.md#restack` for the
> unmerged PRs above `{head}`. The previous tip was `{old tip}`.
> Return the heads pushed and any unresolved conflicts.

Then continue to the next PR up.

### 3. Done

When every row is `mergeable` (or terminally `paused`/`blocked`), report a final
table: each task → PR URL → status. State plainly which PRs are mergeable now,
which wait on human approval, and which are paused/blocked with the reason.
Merging is the user's to do (stacks merge bottom-up, see
`{skills}/vcs/ops/stack.md`).

## Stop and surface (don't push through)

- An implement subagent kicks back → §1b: stop, surface, let the user decide.
  Never auto-implement a missing blocker or paper over a design contradiction.
- A task can't be linearized into the stack (divergent multi-blocker) → ask
  which parent to base on.
- A babysit pauses (ambiguous review comment, large fix beyond fix-pr's scope
  gate, thrash, unrelated CI that survives one recovery pass) → relay and stop.
- A VCS subagent reports a non-fast-forward rejection or a genuinely
  ambiguous semantic conflict → stop and ask. Don't force past it.

## Checklist

- [ ] **Enumerated** via a read-only subagent. Graph acyclic, blockers present.
- [ ] **Ledger** written at `$PLAN_DIR/{slug}/.implement-all.md`. Updated after
      every subagent returns.
- [ ] **Orchestrator stayed clean**: no code edits, diffs, CI logs, or
      repo-mutating commands run in the main context - all delegated.
- [ ] **Serialized**: never more than one repo-mutating subagent at a time. None
      backgrounded.
- [ ] **Per task**: positioned → implemented (opus subagent, implement skill) →
      stacked PR opened. Kick-backs stopped the flow.
- [ ] **Stack coherent**: stack map or `### PR Stack` sections correct across all PRs.
- [ ] **Babysat bottom-up**: each PR to mergeable. Descendants restacked after
      any base moved.
- [ ] **Final report**: task → PR → status. Pauses/blocks surfaced with reasons.
