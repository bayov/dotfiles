---
name: vcs
description: Commit, push, PRs and PR stacks in Cato repos.
model: sonnet
effort: high
---

## Workflows

Identify the relevant workflows based on the user's request. Multiple workflows
may apply. Every workflow also follows [ops/basics.md](ops/basics.md) (repo
owner and name, push rules).

- [new-pr.md](ops/new-pr.md) → Create new PR
- [update-pr.md](ops/update-pr.md) → Update existing
- [fix-pr.md](ops/fix-pr.md) → Address a PR's failing CI + unresolved review
  comments
- [babysit-pr.md](ops/babysit-pr.md) → Loop fix-pr, watching a PR until mergeable
- [rebase.md](ops/rebase.md) → Rebase PRs and/or local commits
- [sync.md](ops/sync.md) → Fetch latest trunk and rebase all PRs and commits onto it
- [stack.md](ops/stack.md) → PR stacks: shape, PR bodies, restacking

## Where to work

Each new PR or PR stack gets its own clone, so parallel tasks never share a
working copy.

- **Local** (`ws` is on PATH): lease a clone from the pool. In Claude Code,
  call `EnterWorktree` with a short task name. A hook makes it run `ws new`,
  so you get a full clone reset to the latest trunk, not a git worktree. Other
  agents run `ws new <name>` and work in the path it prints (its last line).
  Don't work in `~/projects/*` or the user's own workspaces.
- **Cloud**: the session's own clone is yours. To work on two independent
  things at once, start another session instead of a second clone.
- When the task's PRs are merged or closed, run the `done` skill.

## Delegate to subagents

**If you are the top-level skill invocation (the orchestrator), read
[delegation.md](delegation.md) before starting** for how to delegate the heavy
execution to subagents and keep your context clean.

**If you are a subagent that was handed a workflow, skip that file.** You are
the executor: run the workflow inline yourself. Read this `SKILL.md` for the conventions
below, [ops/basics.md](ops/basics.md) for repo resolution and pushing, plus
your workflow file(s).

## Conventions

**No LLMisms in any generated text** (PR titles, bodies, commit descriptions,
review replies): no em-dashes (`—`) — use a period, colon, comma, or parens
instead; no greetings, praise, filler, or sign-offs. Plain ASCII punctuation.

**Every PR review reply you write starts with `**[Written by <agent>]** `**,
where `<agent>` is your product name (Claude, Codex, Cursor), so the reader can
tell it came from an agent. Examples below use Claude. See
[Reply conventions](ops/fix-pr.md#reply-conventions).

### PR title & body

Each PR is tied to a Linear issue ID (`{team_id}-{number}`, e.g. `ENG-10333`).

**PR title**: `{linear_issue_id} {pr_title}`. Sentence case. ≤80 chars.

Examples:

- `ENG-10333 Move unique-count gauge emission to a cron`
- `HS-10346 Cache shared proto generation to improve CI performance`

**PR body**: As short as possible. The goal is that a reviewer grasps what the
PR is about in one read.

- Open with ONE sentence capturing the essence (e.g. "Move CD Docker layer cache
  from `type=gha` to AWS ECR.").
- Add a second sentence ONLY for a genuinely non-obvious caveat, risk, or
  backward-compat note. Stop there. Most PRs need just the one sentence.
- Never restate the diff. If a reviewer can learn it by reading the code, leave
  it out.
- Avoid "Summary"/"Changes"/"Risk"/"Verification"/"Test" headers unless
  requested by the user.
- Reference related PRs inline (e.g., "uses API introduced in #15053").
- For PRs/commits/files in **other** repos, link with `[...](full_url)`, not
  `owner/repo#123`: repos are private in different orgs, so the shorthand
  doesn't render.
- Omit the body entirely when the title already says it all.
- Wrap code/identifiers in backticks.
- Wrap paths in links (e.g.,
  [`foo/bar.py`](https://github.com/{owner}/{repo}/blob/{commit_sha}/foo/bar.py)).
- When highlighting a code snippet, don't wrap link to ensure widget renders
  natively in GitHub:
  https://github.com/{owner}/{repo}/blob/{commit_sha}/foo/bar.py#L42-L56
  (without backticks).

Examples:

```
Bumps ruff 0.14.7 -> 0.15.15. All `*.py` changes are automatic ruff fixes.
```

```
Move CD Docker layer cache from GH storage to AWS ECR (`ci-build-cache` repo).
```

### Commit description

Short, imperative mood, ≤72 chars, no Linear issue key.

- Good: `Remove foo reference from MONOREPO-MAP`
- Bad: `HS-10349 - removed foo reference from monorepo map`

No need for an extended description; a one-line title suffices. Commits are
squash-merged anyway, so only PR descriptions are durable.

## Before opening or updating a PR

Run from repo root, scoped to each service touched:

- `just pre-commit` - Global pre-commit hooks (format, lint).
- `just {service_path}/ pre-commit` - Per-service pre-commit. Run after global.
- `just {service_path}/ {test_recipe}` - Relevant per-service tests. Varies by
  service.

If the change touches:

- FastAPI routes or protos → `just generate-api-clients` (**expensive**: Only
  run if generated client files are missing or stale/broken).
- `schema/` ORM → `just migrations "{message}"`.
- Go module deps changed → run `go mod tidy` in each affected service directory
  first; only run `just generate-api-clients` if `go mod tidy` still fails or
  generated client files are missing (**expensive**).
