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

To hand a task to a Claude session from another agent, use `cc-session` (see
`cc-session --help`), not `claude` directly. Run it as a plain command, with no
pipes or redirects.

## Which model

When you start a subagent or hand off a task, pick the cheapest model that fits:

- Search: Claude Haiku. Routine edits and notes: Claude Sonnet.
- A well-defined coding task: Codex Astra at medium effort, the `codex exec`
  default.
- Hard or risky work: Codex Astra at high effort (`codex exec -p deep`) or
  Claude Fable.
- Anything else: Claude Opus.

Don't switch models inside a session. It pays for the whole conversation again.
