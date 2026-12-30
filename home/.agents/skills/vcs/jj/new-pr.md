# New PR

Create new PR from local edits/commits.

## 1. Prepare working-copy state

The edits to publish should already be on `@` and/or its ancestors up to the
base.

## 2. Resolve the Linear issue

The new PR must be tied to a Linear issue. Identify the issue ID:

1. **User supplied an issue ID** (e.g. `HS-10349`) → use it.
2. **`.task-reference` exists at repo root** → resolve the Linear issue ID by
   running the vcs skill's `scripts/resolve-task-reference.sh` from inside the
   repo. If `.task-reference` exists but resolving fails, stop and ask the user
   to `/linear-sync` first.
3. **Otherwise** → create a new Linear issue with the vcs skill's
   `scripts/create-issue.sh "{title}" "{team}"`.
   It prints the new issue identifier (e.g. `HS-1234`). Pick `{team}` per
   [Team routing](#team-routing).

### Team routing

Pick the team per `20-knowledge/company/linear-team-routing.md` in the notes
vault (`~/notes` locally, or the `notes` repo next to dotfiles in cloud). It maps code areas to teams, because that's internal
detail that stays out of this public repo. Without the vault, use `R&D`.

On `team 'X' not found` (exit 2), retry once with `R&D` as the team argument and
tell the user team selection failed. Ask the user to confirm the team only if
both attempts fail.

## 3. Resolve the base

If the relevant local changes/commits sit cleanly on top of `trunk()`, then the
base is `trunk()`. If they sit on top of another PR bookmark, the base is the
bookmarked PR, which will make the new PR a **stacked PR**. Follow
[Stacked PR Guidelines](stack.md).

## 4. Publish

1. If `.task-reference` exists at repo root, `rm .task-reference` now (before
   any describe/snapshot, so the marker doesn't land in the published commit).
2. Ensure every commit in the PR has a meaningful description
   ([Commit description](../SKILL.md#commit-description)). `jj describe -m "..."`
   any that don't.
3. Create new bookmark `{linear-issue-id-lowercase}-{kebab-title}`. ≤80 chars;
   trim the title, never the key. Example:
   `eng-10333-move-unique-count-gauge-emission-to-a-cron`.
4. `jj git push --bookmark {bookmark}`. On "Non-tracking remote bookmark
   exists", run `jj bookmark track {bookmark}@origin` and retry.
5. `gh pr create --draft --head {bookmark} --title "..." --body "..."` with title
   and body per [Conventions](../SKILL.md#conventions). It opens as a
   [draft](basics.md#drafts).
   - For a new stacked PR:
     - Use `gh pr create ... --base {base-bookmark}` to stack on the parent PR.
     - Register the chain with GitHub:
       `gh stack link {bottom-pr} ... {new-pr} --base "$TRUNK"` (PR numbers,
       bottom to top), then verify, per
       [Stacked PR Guidelines](stack.md) §2. On a repo without
       native stacks, add the `### PR Stack` section instead (§6).

## 5. Output

- The PR URL, and whether it's still a [draft](basics.md#drafts) or ready.
- Single sentence summary about the created/resolved Linear issue.
