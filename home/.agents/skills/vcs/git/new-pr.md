# New PR

Create a PR from local edits or commits.

## 1. Prepare working-tree state

Follow [Pushing](basics.md#pushing). Inspect the edits and commits since the
intended base. Keep unrelated changes out.

## 2. Resolve the Linear issue

Tie the PR to a Linear issue.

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

Use `BASE=$TRUNK` for an ordinary PR. For work on another PR's tip,
set `BASE` to that PR's branch name and follow [stack.md](stack.md).
Check the parent with
`gh api "repos/$OWNER/$REPO/pulls?head=$OWNER:$BASE&state=open"`.

## 4. Publish

1. Remove `.task-reference` after resolving it. Keep it out of every commit.
2. Set `BRANCH="${AGENT_BRANCH_PREFIX:-}${issue_lower}-${kebab_title}"`.
   Trim only the title to fit 80 characters including the prefix.
   Check for a PR first with
   `gh api "repos/$OWNER/$REPO/pulls?head=$OWNER:$BRANCH&state=open"`.
   If it exists, follow [update-pr.md](update-pr.md). Otherwise run
   `git switch -c "$BRANCH"` at the intended tip unless already on it.
3. Run the [pre-PR checks](../SKILL.md#before-opening-or-updating-a-pr).
   [Commit](basics.md#commit) any edits. Check every
   [commit description](../SKILL.md#commit-description). Reword missing
   descriptions only on unpublished commits.
4. `git push -u origin "$BRANCH"`. Stop on rejection.
5. Follow [Conventions](../SKILL.md#conventions) and create the PR as a
   [draft](basics.md#drafts).

   ```bash
   gh api repos/$OWNER/$REPO/pulls -f title="$TITLE" -f head="$BRANCH" \
     -f base="$BASE" -f body="$BODY" -F draft=true --jq .html_url
   ```

   For a stack, [link and verify](stack.md#2-create-or-extend-a-stack) or
   update every `### PR Stack` section per §6.

## 5. Output

- The PR URL, and whether it's still a [draft](basics.md#drafts) or ready.
- One sentence about the created or resolved Linear issue.
