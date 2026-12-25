---
name: done
description: Finish a task and release its pool clone. Use when the user says the task is done ("/done", "we're done", "wrap up", "clean up"), or on your own when you see the task's last PR merged or closed.
---

# Done

Releases the clone a task leased with `ws new` (or Claude's `EnterWorktree`),
so the pool can hand it to the next task.

## 1. Find the clone

- The clone is the repo you work in, when it's under `~/workspaces/pool/`.
- In a cloud session there is no pool clone. Say the task is done and stop.
- Not in a pool clone locally: `ws ls` shows leases. Release only the one this
  task leased, never another task's.

## 2. Check the PRs

For each local branch, check its PR:

```bash
gh pr list --head "$BRANCH" --state all --json number,state,url
```

If any PR is still open, list them and stop, unless the user said to release
anyway.

## 3. Check for local work

Look for uncommitted changes and for commits that no remote branch has, per
[Inspect](../vcs/ops/basics.md#inspect). If there are any, show them to the
user and ask. Pass `--force` (which
discards that work) only after the user says yes.

## 4. Release

- **Claude Code in a worktree session** (from `EnterWorktree` or `claude -w`):
  call `ExitWorktree` with action `remove` and `discard_changes: true`. Its
  hook runs `ws done`, which refuses when anything is uncommitted or unpushed.
  So this can't lose work, even though the tool can't check the clone itself.
- **Otherwise**: run `ws done <clone path>`.

## 5. Report

One line: the clone released and its merged PRs.
