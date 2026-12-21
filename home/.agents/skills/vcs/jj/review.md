# Gather PR context

For a bare number use [Repo owner and name](basics.md#repo-owner-and-name).
Otherwise use the supplied owner and repo. Set `PR` to the number.
Save title, body, author, base branch (`BASE`), head SHA (`HEAD_SHA`),
files and commits under `$SCRATCH`.

```bash
gh pr view "$PR" -R "$OWNER/$REPO" --json title,body,author,baseRefName,headRefOid,files,commits
gh pr diff "$PR" -R "$OWNER/$REPO" > "$SCRATCH/diff.patch"
```

Use the reviewThreads query in [fix-pr.md](fix-pr.md) §5. Keep every
thread, including resolved ones. Remove the isResolved filter. Collect
all pages and replies, including any beyond the first 20.
Save all threads in `$SCRATCH/threads.json`.

## PR checkout

Use a local checkout for searches to avoid hitting API rate limits.

```bash
git clone --filter=blob:none --no-checkout --depth 1 \
  https://github.com/$OWNER/$REPO "$SCRATCH/repo"
git -C "$SCRATCH/repo" fetch --depth 1 --filter=blob:none origin \
  "pull/$PR/head:pr-head" "$BASE:base"
git -C "$SCRATCH/repo" sparse-checkout set <package roots of changed files>
git -C "$SCRATCH/repo" checkout pr-head
```

GitHub code search only indexes the default branch. Check the local SHA
against `HEAD_SHA` before reviewing.

## Read base

Run `git -C "$SCRATCH/repo" show "base:<path>"` for the base version.

## Calibrate

Fetch the signed-in user's login with `gh api user --jq .login`.
Read `gh api --paginate repos/$OWNER/$REPO/pulls/$PR/comments` and
`gh api --paginate repos/$OWNER/$REPO/pulls/$PR/reviews`. Keep that user's
submitted comments and review bodies.
