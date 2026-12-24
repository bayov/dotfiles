---
name: done
description: Finish a task and release its pool clone. Use when the user says the task is done ("/done", "we're done", "wrap up", "clean up"), or on your own when you see the task's last PR merged or closed.
---

# Done

Releases the clone a task leased with `ws new` (or Claude's `EnterWorktree`),
so the pool can hand it to the next task.

## 1. Find the clone

- The clone is the repo you work in, when it's under `~/workspaces/pool/`.
- Not in a pool clone locally: `ws ls` shows leases. Release only the one this
  task leased, never another task's.

## 2. Check the PRs

For each local branch, check its PR. `gh api` fills in `{owner}` and `{repo}`
from the current repo:

```bash
gh api "repos/{owner}/{repo}/pulls?head={owner}:$BRANCH&state=all" \
  --jq '.[] | "\(.number) \(if .merged_at then "merged" else .state end) \(.html_url)"'
```

If any PR is still open, list them and stop, unless the user said to release
anyway.

## 3. Repo-specific steps

If the repo has its own finish steps documented (e.g. a `## Done` section in its
AGENTS.md or CLAUDE.md), follow them too.

## 4. Release

- **Claude Code in a worktree session** (from `EnterWorktree` or `claude -w`):
  call `ExitWorktree` with action `remove` and `discard_changes: true`. Its
  hook runs `ws done`.
- **Otherwise**: run `ws done <clone path>`.

`ws done` refuses when the clone has uncommitted changes, stashes, or commits
no remote has (detached HEAD commits included), and lists them. So releasing
can't lose work. When it refuses, show the user what it listed and ask. Rerun
with `ws done --force <clone path>` (which discards that work) only after they
say yes.

## 5. Report

One line: the clone released and its merged PRs.
