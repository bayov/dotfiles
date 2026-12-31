## Where to work

Each PR or PR stack in a work repo (anything under `~/projects`, like haka)
gets its own full git clone from the pool in `~/workspaces/pool`. That way
parallel tasks never share a working copy. Before you change code there:

- In Claude Code, call `EnterWorktree` with a short task name. A hook turns it
  into `ws new`, so you get a clone reset to the latest trunk, not a git
  worktree.
- Other agents run `ws new <name>` from inside the repo, then work in the path
  it prints (its last line).

Reading code in `~/projects/*` is fine, but don't change it there or in the
user's own `~/workspaces/r*` workspaces. Personal repos (`~/dotfiles`,
`~/notes`) push straight to `main`, so edit those in place.

When the task's PRs are merged or closed, run the `done` skill.

## Which model

When you start a subagent or hand off a task, pick the cheapest model that fits:

- Search: Claude Haiku. Routine edits and notes: Claude Sonnet.
- Hard or risky work: Claude Fable.
- Anything else, coding included: Claude Opus.

Claude and Codex work separately. Don't start one from the other unless I ask.

Don't switch models inside a session. It pays for the whole conversation again.
