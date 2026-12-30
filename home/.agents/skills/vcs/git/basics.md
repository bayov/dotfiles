# Basics (Git)

Use GitHub REST through `gh api` throughout, because Claude cloud blocks
GraphQL. The one exception is
[resolving bot threads](codex-reviews.md#closing-a-codex-comment).

## Repo owner and name

```bash
url=$(git remote get-url origin)
slug=${url%/}
slug=${slug%.git}
REPO=${slug##*/}
parent=${slug%/*}
OWNER=${parent##*[:/]}
echo "$OWNER/$REPO"
```

For PR URLs use the supplied owner and repo. See [Inspect](#inspect) for trunk.

## Pushing

One branch per PR. Start names with `${AGENT_BRANCH_PREFIX}` (default empty).
Claude scheduled tasks set it to `claude/` and may push only those branches.
Check every destination, including stack members.

Before editing, run `git fetch origin` and `git status -sb`. With the matching
upstream, `git merge-base --is-ancestor HEAD @{u}` succeeds if HEAD is pushed.
Otherwise check against `origin/$BRANCH` if it exists. Stop if behind or
diverged. Always commit new edits on top.

Use `git push origin "$BRANCH"`. Stop on rejection. Only rebase, sync and
explicit rewrites may use `--force-with-lease`. First verify each fetched tip
is an ancestor of its local branch. Don't refresh leases mid-rewrite.

## Inspect

For cm use `TRUNK=main`. Otherwise [resolve origin](#repo-owner-and-name),
set `TRUNK=$(gh api repos/$OWNER/$REPO --jq .default_branch)` once and
substitute it for `main` throughout.

```bash
git status
git diff
git diff --cached
git log --oneline "origin/$TRUNK..HEAD"
git log -n 15 --format=%s "origin/$TRUNK"
```

- `pr <number>` sets `PR`. Fetch the diff and paths with
  `gh api repos/$OWNER/$REPO/pulls/$PR -H 'Accept: application/vnd.github.diff'`
  and `gh api --paginate repos/$OWNER/$REPO/pulls/$PR/files --jq '.[].filename'`.
- `range <commits>` uses `git diff <commits>` (e.g. `A..B`). Default to
  `git diff "origin/$TRUNK...HEAD"`. Without branch commits, diff the working
  tree with `git diff --merge-base "origin/$TRUNK"`. Check untracked files too.
  Add `--name-only` to the same diff for paths.
- For task verification, check the subject (`git log -1 --format=%s`).
  If empty or task edits remain uncommitted, ask the user to finish and retry.

## Commit

Stage with `git add -- <paths...>`, inspect `git diff --cached` and run
`git commit -m "<message>" -- <paths...>`. For everything use `git add -A`
then `git commit -m "<message>"`. Later edits go in a new commit on top.

## Read trunk

Run `git fetch origin`, then `git show "origin/$TRUNK:<path>"` for a file
or `git ls-tree -r --name-only "origin/$TRUNK" -- <dir>` for a tree.
