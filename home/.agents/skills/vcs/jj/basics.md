# Basics (jj)

Repo resolution and push rules shared by every workflow.

## Repo owner and name

Workflow `gh api` snippets reference `$OWNER`/`$REPO`. Resolve them once from
the origin remote:

```bash
url=$(jj git remote list | awk '$1=="origin"{print $2}')
OWNER=$(printf '%s' "$url" | sed -E 's#\.git$##; s#^.*[:/]([^/]+)/[^/]+$#\1#')
REPO=$(printf  '%s' "$url" | sed -E 's#\.git$##; s#^.*/([^/]+)$#\1#')
echo "$OWNER/$REPO"
```

`$OWNER`/`$REPO` in the workflow snippets are placeholders.

## Drafts

Open every PR as a draft. Codex reviews ready PRs again on most pushes, and
those reviews are paid from our Codex credits. It skips drafts. CI runs on
drafts too, so nothing else changes while we work.

Mark a PR ready once CI is green on its head and we don't plan more changes to
it or to the PRs below it in the stack, because restacking pushes it again. Do
it right away when the user asks for a ready PR. Never turn a ready PR back into
a draft on your own, because reviewers may already be on it.

Mark it ready with `gh pr ready $PR`.

## Pushing

Pushes must be fast-forward: never amend or rewrite an already-pushed commit —
new edits go in commits on top (update-pr, fix-pr). The exception is
rebase/sync, which rewrite history by design and force-update the push. A
non-fast-forward rejection outside a rebase → stop and ask.

**Before editing files, check whether `@` is already pushed.** In jj the working
copy is itself a commit, so file edits land in `@` automatically. If `@` is a
pushed commit, those edits silently rewrite pushed history and you must later
split them into a separate commit to keep the push fast-forward. Avoid this:
when `@` is pushed, run `jj new` first so edits land in a fresh commit on top.
Check with:

```bash
jj log -r '@ & ::remote_bookmarks()' --no-graph -T commit_id | grep -q . \
  && echo "@ is pushed — run 'jj new' before editing" || echo "@ is unpushed — safe to edit"
```

## Inspect

For stack planning, resolve trunk once with
`TRUNK=$(gh repo view --json defaultBranchRef -q .defaultBranchRef.name)`.

```bash
jj status
jj diff
jj log -r 'trunk()..@' --no-graph
jj log -r '::trunk()' -n 15 --no-graph -T 'description.first_line() ++ "\n"'
```

- `pr <number>` uses `gh pr diff <number>` for content and paths.
- `range <revset>` uses the supplied revset. Otherwise use the bookmark at or
  near `@` against `trunk()`. Without a bookmark use `trunk()..@`.
  Run `jj diff -r '<revset>'` and `jj diff --name-only -r '<revset>'`.
- For task verification, if `@` has no description, ask the user to describe
  `@` and retry.

## Commit

```bash
jj commit <paths...> -m "<message>"   # leave out <paths> to commit everything
```

To describe the current change use `jj describe -m "<message>"`. To start a
new change use `jj new`. Follow [Pushing](#pushing) before editing.

## Read trunk

Run `jj git fetch`, then `jj file show -r 'trunk()' <path>` for a file or
`jj file list -r 'trunk()' <dir>` for a tree. Leave the working copy in place.
