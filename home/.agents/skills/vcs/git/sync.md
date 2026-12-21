# Sync

Rebase all our local work onto the latest trunk. Only publish open PR
branches. Use the actual trunk in place of `main`.

## 1. Fetch

Note the starting branch, SHA and old remote tips. Preserve uncommitted
work with `git stash push -u` if needed. Give detached local work a
[prefixed branch](basics.md#pushing) before switching away.
Run `git fetch origin` once.

## 2. Enumerate

```bash
git branch -vv --no-merged origin/main
git log --branches --not origin/main --graph --decorate --oneline
gh api --paginate "repos/$OWNER/$REPO/pulls?state=open" \
  --jq '.[] | [.number,.user.login,.head.ref,.base.ref] | @tsv'
```

Group our local tips into independent chains by ancestry and PR base.
Include unpublished work. Exclude others' branches. Check closed PRs with
`gh api "repos/$OWNER/$REPO/pulls?head=$OWNER:$BRANCH&state=closed"`
and confirm `.merged_at` and head SHA before skipping squash-merged work.
Keep the old boundaries of any merged or moved parents. If a PR branch
has unpublished commits, keep them on a separate prefixed branch before
rewriting. Move the local PR branch back to its verified published tip.

## 3. Rebase

Follow [rebase.md](rebase.md) §§1-3 for each chain, deferring pushes and
retargets to §§4-5 below. Check [stack.md](stack.md) §1 first.
Run `git rebase --update-refs origin/main` from each linear chain's top.
If a parent merged or moved, use the corresponding `--onto` case instead.
For branches sharing a parent, move it once, then replay each remaining
child chain from the recorded old parent onto its new tip.

## 4. Retarget bases

Identify new bottoms whose previous base merged. After the push, update
only those bases per [stack.md](stack.md) §6. For native stacks follow §5
there and adopt GitHub's updated tips. Refresh descriptions as needed.

## 5. Push

Verify diffs and push each open stack atomically per [stack.md](stack.md) §4.
For standalone PRs use `git push --force-with-lease origin "$BRANCH"`.
Stop on rejection. Never push local-only work or retarget it.

## 6. Working copy

Return to the starting branch or its saved local branch. Verify it followed
its parent. Restore only the stash created in §1 with `git stash pop`.
Report any conflicts.

## 7. Conflicts

Resolve each paused rebase per [rebase.md](rebase.md#3-conflicts). Ask
about ambiguous changes before continuing.
