# Update PR

Keep the reviewed commits intact. New commits squash together on merge.
Only rewrite pushed commits for a [rebase](rebase.md), [sync](sync.md) or
an explicit user request.

## Steps

1. Check [Pushing](basics.md#pushing). Confirm `git branch --show-current`
   matches the PR's `.head.ref` and the remote tip is in this branch.
   If a published commit was rewritten locally, stop and ask.
2. Run the [pre-PR checks](../SKILL.md#before-opening-or-updating-a-pr).
   [Commit](basics.md#commit) the edits on top with a short
   [description](../SKILL.md#commit-description).
3. `git push origin "$BRANCH"`. Stop and ask on rejection. For a stack,
   record the old tip first and [restack descendants](rebase.md#2-stack).
4. If the PR text or base needs updating, send only the changed fields.

   ```bash
   gh api -X PATCH repos/$OWNER/$REPO/pulls/$PR \
     -f title="$TITLE" -f body="$BODY" -f base="$BASE"
   ```
