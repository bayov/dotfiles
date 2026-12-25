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

Pick the team that owns the **code being changed**. Match top-level
directories first, then use the topic rules. Default to `R&D`.

Pass the exact Linear team name without the issue prefix to
`create-issue.sh "{title}" "{name}"`. The script matches `viewer.teams`.
Only teams you belong to are listed. Code owned by other teams (end-users /
browser extension, AI Scout, AI Security for Apps / Guard policy UI) defaults to
`R&D`, since you cannot file to a team you are not a member of.

| Team (issue prefix)              | Owns                                                                                                                                              | Typical changes                                                                                                                  |
| -------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| **Aim Engine** (`ENG-`)          | `engine/`, `classifiers_monitoring/`                                                                                                              | Detectors, classifiers, PII/secrets/PHI/TSI logic, model serving, regex/perf, detection metrics                                  |
| **AI Security Platform** (`FW-`) | `firewall/`, the AI Security API service, Outpost, Guards/FirewallKey, config-sync                                                                | Firewall gateway, API, Outpost deployment, Guard/Key migrations, CRDs, MFE↔FE alignment                                          |
| **R&D** (`HS-`)                  | `libraries/`, `schema/`, `protos/`, `openapi/`, `deployment/`, `justfiles/`, `.github/`, monorepo root, generated-client tooling, repo-wide CI/CD | Shared infra, CI/CD, monorepo tooling, deploys, cross-cutting refactors, and any product area owned by a team you cannot file to |

**Tie-breakers**

- A change touches multiple product directories → `R&D` if it's shared infra
  (`libraries/`, `schema/`, protos, CI). Otherwise pick the team whose feature
  is the _driver_ of the change.
- A change in `discovery/api_server/` (the monolith) → route by the app under
  `apps/` it touches. A Guard/firewall app → `AI Security Platform`. A detection
  app → `Aim Engine`. Anything owned by a team you cannot file to (e.g.
  `apps/ai_scout_be`) or pure monolith plumbing (auth, dependencies, shared
  routers) → `R&D`.
- A change in `web/webapp_workspace/webapp/` → route by the product surface the
  page/feature belongs to. Webapp-wide chrome, or a page owned by a team you
  cannot file to (e.g. a Scout page → AgenTeam, a Guard policy page → AI
  Security for Apps) → `R&D`.
- Bug fix → team that owns the code path, even if the bug was reported by
  another team.
- Genuine ambiguity → R&D, and surface the call to the user.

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
5. Follow [Conventions](../SKILL.md#conventions) and create the PR.

   ```bash
   gh api repos/$OWNER/$REPO/pulls -f title="$TITLE" -f head="$BRANCH" \
     -f base="$BASE" -f body="$BODY" --jq .html_url
   ```

   For a stack, [link and verify](stack.md#2-create-or-extend-a-stack) or
   update every `### PR Stack` section per §6.

## 5. Output

- The PR URL.
- One sentence about the created or resolved Linear issue.
