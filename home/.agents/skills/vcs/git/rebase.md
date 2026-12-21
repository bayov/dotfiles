# Rebase

Start clean. Run `git fetch origin` once and check [Pushing](basics.md#pushing).
Use the actual trunk in place of `main`. Stop on push rejection.

## 1. Single PR

1. Confirm `.base.ref` with `gh api repos/$OWNER/$REPO/pulls/$PR`.
   Use §2 if this PR has a parent or children in a stack.
2. `git switch "$BRANCH"` then `git rebase origin/main`.
3. Check the diff. For a PR run
   `git push --force-with-lease origin "$BRANCH"`. Leave local work local.

## 2. Stack

1. Follow [stack.md](stack.md) §1. Check `.merged` and `.base.ref` on
   each PR. Skip merged PRs. If GitHub already rebased a native stack,
   adopt its new heads per §5 there before doing anything else.
2. Pick one operation on the remaining chain.
   - Sync the whole stack from its top with `git rebase --update-refs origin/main`.
   - After a bottom merge use [stack.md](stack.md) §6 with the last merged
     tip as `<old-bottom>`. Keep that SHA even if the branch disappears.
   - When a parent moved, replay only its descendants with
     `git rebase --onto "$PARENT" "$OLD_PARENT_SHA" "$TOP" --update-refs`.
     Use the old parent tip the children were built on. Skip if already
     restacked. If the old boundary is unclear, ask.
3. Check `git log --graph --decorate --oneline origin/main..$TOP`
   and verify each PR diff against its new parent.
4. Push the surviving stack atomically per [stack.md](stack.md) §4.
5. If the old bottom merged, retarget only the new bottom to trunk
   per §6 there. Keep the other bases and refresh the stack descriptions.

## 3. Conflicts

Git pauses at each conflict. Read `git status`, resolve the files,
`git add -- <resolved-paths>` and `GIT_EDITOR=: git rebase --continue`.
Repeat until complete. Ask only on genuinely ambiguous semantic conflicts.
Never push a partial rebase.
