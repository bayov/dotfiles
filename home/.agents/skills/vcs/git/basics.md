# Basics (Git)

Use GitHub REST through `gh api` throughout, because Claude cloud blocks
GraphQL. The exceptions are
[resolving bot threads](codex-reviews.md#closing-a-codex-comment) and
[marking a PR ready](#drafts).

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

## Drafts

Open every PR as a draft. Codex reviews ready PRs again on most pushes, and
those reviews are paid from our Codex credits. It skips drafts. CI runs on
drafts too, so nothing else changes while we work.

You decide when a PR is ready, so don't ask the user. Check it each time you
finish work on a PR, and wait for CI if it's still running. Mark the PR ready
when all of these hold:

- CI is green on its head.
- You read the whole PR diff again and don't plan more changes to it.
- No open comment still needs a code change or an answer from the user.
- Every PR below it in the stack is ready or merged. Changing a lower PR pushes
  this one again, so go from the bottom up. The lower PRs don't have to be
  merged first.

When one of these doesn't hold and you can't fix it, leave the draft and tell
the user what it's waiting for. Tell them which PRs you marked ready too.

When the user asks for a ready PR, mark it right away. A ready PR stays ready
while you fix review comments. Never turn it back into a draft on your own,
because reviewers may already be on it.

REST can't mark a PR ready:

```bash
if [ "${CLAUDE_CODE_REMOTE:-}" = true ]; then
  # Claude cloud blocks GraphQL. Its GitHub proxy has this route instead.
  gh api -X POST repos/$OWNER/$REPO/pulls/$PR/ccr/ready_for_review
else
  gh api graphql -f id="$(gh api repos/$OWNER/$REPO/pulls/$PR --jq .node_id)" -f query='
    mutation($id:ID!){markPullRequestReadyForReview(input:{pullRequestId:$id}){
      pullRequest{isDraft}}}'
fi
gh api repos/$OWNER/$REPO/pulls/$PR --jq .draft # must print false
```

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
