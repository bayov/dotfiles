# Stacked PR Guidelines

One branch per PR. The bottom PR targets `main`. Each higher PR targets
the branch immediately below it. Use the actual [trunk](basics.md#inspect)
in place of `main`.

On `cato-aisecurity/haka`, GitHub shows the stack map and retargets PRs
as they merge. Check `gh api repos/$OWNER/$REPO/stacks`. On 404 use §6.
Surface other errors.

## 1. Git branches

Check `git --version` once. `--update-refs` needs Git 2.38 or newer.
Before rewriting, [check remote tips](basics.md#pushing) and inspect
`git log --graph --decorate --oneline origin/main..$TOP`. Record old tips.
Check `git worktree list`. Git skips branches checked out elsewhere and
can move unrelated branches pointing into the range. Stop if either affects
the rewrite. Start with a clean tree.

## 2. Create or extend a stack

1. [Create each PR](new-pr.md) bottom-up. Check `.base.ref` against the
   previous `.head.ref`. Native stacks require 2-100 PRs in the same repo.
2. On a repo with native stacks, check membership and order first.

   ```bash
   gh api "repos/$OWNER/$REPO/stacks?pull_request=$PR" \
     --jq '.[0] | {stack: .number, base: .base.ref, prs: [.pull_requests[].number]}'
   ```

   If new, send PR numbers bottom to top. Skip already linked PRs.

   ```bash
   echo '{"pull_requests":[15052,15071,13571]}' |
     gh api -X POST repos/$OWNER/$REPO/stacks --input -
   ```

3. Repeat the membership check. Verify the base, order and `.stack.position`
   on `gh api repos/$OWNER/$REPO/pulls/$PR` (1 at the bottom).

### Appending later

Create the PR against the old top branch. Append only the new numbers.

```bash
echo '{"pull_requests":[14573]}' |
  gh api -X POST repos/$OWNER/$REPO/stacks/$STACK/add --input -
```

### Reordering or inserting mid-stack

Native stacks only append. To reorder, dissolve with
`gh api -X POST repos/$OWNER/$REPO/stacks/$STACK/unstack`, correct the branch
ancestry and [PR bases](update-pr.md), then link again. Merged, merging
or queued PRs stay put.

## 3. PR descriptions

Use [normal bodies](../SKILL.md#pr-title--body). On native stacks remove
any old `### PR Stack` section and its rule when editing the body. Inline
references to siblings are fine. Elsewhere use §6.

## 4. Keeping the stack mergeable

Keep history linear. On native stacks, protection applies against the stack
base. Every PR through the one merging needs approval and green checks.

For ordinary edits, [append commits](update-pr.md) and restack descendants.
To fix a specific commit mid-stack, start on the top branch, stage the fix
and use the parent of the bottom commit as `<base>`. No editor opens.

```bash
git commit --fixup <sha>
GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash --update-refs <base>
```

To sync with trunk, run `git fetch origin`, verify tips, then run
`git rebase --update-refs origin/main` from the top branch. Follow
[rebase.md](rebase.md) for conflicts and moved parents.

Verify each parent is still an ancestor and each PR diff is correct. Push
all open stack branches together, listing each by name. Exclude trunk,
merged branches and local-only work. Stop on rejection.

```bash
git push --atomic --force-with-lease origin <every stack branch>
```

## 5. Merging

Merge only on request. A native merge lands the target and every open PR
below it atomically. Choose the bottom to merge one or the top to merge all.
A closed PR in the middle blocks everything above it.

```bash
echo '{"merge_method":"squash","merge_action":"default"}' |
  gh api -X PUT repos/$OWNER/$REPO/pulls/$PR/merge-async --input -
gh api repos/$OWNER/$REPO/pulls/$PR/merge-async/$UUID
```

Poll the returned UUID until `merged`, `enqueued` or `failed`. Rules apply
during execution. A queued PR still has to merge.

After a partial native merge, GitHub rebases and retargets survivors.
Fetch and verify the server changes. For each clean surviving branch with
its pre-merge remote SHA recorded, run
`git rebase --onto "origin/$BRANCH" "$OLD_REMOTE_SHA" "$BRANCH"` to keep
only unpublished commits on top. Don't push the old heads back.
Leave merged entries in the map.

## 6. Fallback: hand-written `### PR Stack` (repos without native stacks)

Include this section in every PR body.

```md
<!-- Regular PR description here -->

---

### PR Stack

- ↑ #15052
- ↑ #15071
- ↑ #13571
- ↑ **Current** (`#14573`)
- ↑ #14566
- ↑ #14569
- ○ `main`
```

Keep a blank line above and below `---`. List the tip first. Each ↑ points
to a PR based on the entry below it. Wrap the current number in backticks
to avoid self-linking. End with ○ and the actual trunk name.

On additions or ancestry changes, refresh every body, preserving its text.
Keep merged PRs for context. Omit individual references at the user's request.

```bash
gh api -X PATCH repos/$OWNER/$REPO/pulls/$PR -f body="$BODY"
```

Merge one at a time from the bottom with
`gh api -X PUT repos/$OWNER/$REPO/pulls/$PR/merge -f merge_method=squash`.
When the bottom merges, fetch and drop its old tip from the remaining stack.

```bash
git rebase --onto origin/main <old-bottom> <top> --update-refs
```

Push as in §4, then retarget the next PR if needed.

```bash
gh api -X PATCH repos/$OWNER/$REPO/pulls/$N -f base=main
```
