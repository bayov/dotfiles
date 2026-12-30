# Fix PR

Find failing CI and open review comments, work through each and report.
Keep human replies private for the user. Handle Codex feedback directly
and wait for re-review after every push.

## 1. Resolve repo

Set `OWNER` and `REPO` per [Repo owner and name](basics.md#repo-owner-and-name).
Use GitHub REST, with the exceptions in [basics](basics.md).

## 2. Determine PR number

Use the user's PR number or infer it from context. Otherwise check the
current branch, then local branches on the path back to trunk, nearest first.

```bash
BRANCH=$(git branch --show-current)
gh api "repos/$OWNER/$REPO/pulls?head=$OWNER:$BRANCH&state=open" --jq '.[].number'
git log --decorate=short --decorate-refs='refs/heads/*' --oneline "origin/$TRUNK..HEAD"
```

Repeat the lookup for each candidate until you find the nearest open PR.
URL-encode names with query delimiters. Set `PR`. If unclear, stop and ask.

## 3. Validate checkout & position working tree

```bash
gh api repos/$OWNER/$REPO/pulls/$PR \
  --jq '{head: .head.ref, repo: .head.repo.full_name, base: .base.ref,
         sha: .head.sha, state, mergeable, mergeable_state}'
BRANCH=$(gh api repos/$OWNER/$REPO/pulls/$PR --jq .head.ref)
git fetch origin && git switch "$BRANCH"
```

Fresh clones and cloud sessions often have only `origin/$BRANCH`. Then
`git switch` creates the local tracking branch. Stop if the switch fails, the
head repo is wrong, the PR is closed or there are unrelated edits. Follow
[Pushing](basics.md#pushing) and verify HEAD matches the PR SHA before fixing.
Record the old tip for descendants.

- Unknown mergeability (`null` or `unknown`) means poll again.
- For conflicts (`mergeable == false` or `mergeable_state == "dirty"`),
  [rebase](rebase.md) onto the actual base first. For stacks, use the
  parent branch and carry the descendants along. Resolve per §3 there.
  Return to the PR branch and refresh the head SHA.
- Otherwise keep history intact. Put fixes in new commits on top.

## 4. Write `action_items.md`

Before collecting blockers, create or reopen the checklist. Preserve
previous decisions and drafts across cycles.

```bash
NOTES="${TMPDIR:-/tmp}/fix-pr/$OWNER-$REPO-$PR"
mkdir -p "$NOTES" && touch "$NOTES/action_items.md"
```

```markdown
# PR #$PR action items

## CI

- [ ] <check name> - <one-line failure>

## Comments

- [ ] @<author> on <path>:<line> - <first line>
      root <id>, latest <id>, <comment URL>
```

## 5. Collect blockers

### Failing CI checks

Always use the current PR head. Inspect both check runs and commit statuses.

```bash
SHA=$(gh api repos/$OWNER/$REPO/pulls/$PR --jq .head.sha)
gh api --paginate repos/$OWNER/$REPO/commits/$SHA/check-runs \
  --jq '.check_runs[] | {name,status,conclusion,details_url}'
gh api --paginate repos/$OWNER/$REPO/commits/$SHA/status \
  --jq '.statuses[] | {context,state,description,target_url}'
```

List failed, cancelled, timed out, stale or action-required checks and
error/failure statuses. Track queued, pending and running checks separately.
For Actions, read the job ID from `details_url` or list the run's jobs.
Use the failed job log, or follow the external check link.

```bash
gh api --paginate repos/$OWNER/$REPO/actions/runs/$RUN_ID/jobs \
  --jq '.jobs[] | {id,name,conclusion}'
gh api repos/$OWNER/$REPO/actions/jobs/$JOB_ID/logs
```

### Review threads

Resolve a bot's thread once it's fixed or answered, per
[Closing a codex comment](codex-reviews.md#closing-a-codex-comment). Leave a
thread opened by a person for them or the user to resolve.

REST can't read thread resolution. Treat a thread as open when the last
comment isn't ours. Fetch every author and page, then group replies under
the first comment's numeric ID.

```bash
set -o pipefail
ME=$(gh api user --jq .login)
gh api --paginate --slurp repos/$OWNER/$REPO/pulls/$PR/comments |
  jq --arg me "$ME" 'add // [] | group_by(.in_reply_to_id // .id) |
    map(sort_by(.created_at, .id) |
      {id: (.[0].in_reply_to_id // .[0].id), author: .[0].user.login,
       open: (.[-1].user.login != $me), latest: .[-1].id, comments: .})'
gh api --paginate repos/$OWNER/$REPO/pulls/$PR/reviews \
  --jq '.[] | {author: .user.login, state, commit_id, body}'
```

Stop if the login lookup fails. Record each open thread once.
Keep the root ID for replies, latest ID for
detecting follow-ups and the first author's login to distinguish humans
from bots. Include the path, line and URL. Reuse the same full list for
[Codex reviews](codex-reviews.md). Revisit a handled thread when a new
comment arrives. Never count a failed fetch as an empty list.

## 6. Address items

Work one at a time. Tick each handled item with a one-line outcome.

**Scope gate.** Ask before a broad refactor, behavior or API change, design
decision or edits across many files. Describe the options and tradeoffs.
Proceed on your own only for small, obvious local fixes.

**CI**

1. Compare the log to the [PR diff](basics.md#inspect).
2. If this PR caused it, fix it and push. Rerun if needed.
3. Otherwise leave it untouched. Note it prominently. Look for an existing
   fix with `gh api --paginate "repos/$OWNER/$REPO/pulls?state=open" --jq '.[] | [.number,.title]'`
   or recommend a separate PR.

**Comments**

1. Read the whole exchange and surrounding code. Verify the claim.
2. Fix clear problems. When unsure, pause with 2-3 options and tradeoffs.
3. Draft human replies per §7. Handle bot findings per
   [Closing a codex comment](codex-reviews.md#closing-a-codex-comment).
   Never publish a human reply.

### Push fixes, then close threads

1. Run the [pre-PR checks](../SKILL.md#before-opening-or-updating-a-pr)
   for each affected service. Stop on failure.
2. [Commit and push](update-pr.md) the fixes as a fast-forward. Preserve
   the PR's pushed SHA for replies. Restack children per [stack.md](stack.md).
   For an explicit mid-stack rewrite use the fixup in [stack.md](stack.md)
   §4 instead of appending a commit.
3. Handle the comments as soon as the fix is pushed. Reference that commit.
   Don't wait for CI. Handle any new failures independently.

### Codex re-review gate (ping-pong)

Skip this while the PR is a [draft](basics.md#drafts), because Codex doesn't
review drafts. On a ready PR every push can restart review, so push fixes
together. Wait for [Codex](codex-reviews.md) on the new
SHA. Add new findings to the checklist and repeat §6 until clean or a user
decision is needed. In [babysit-pr.md](babysit-pr.md) the outer loop drives
this check.

## 7. Drafting pending review comments

Keep human replies for the user. Bot responses follow §6.

### Reply conventions

Follow [Conventions](../SKILL.md#conventions). Start every AI reply with
`**[Written by <agent>]** ` using your product name and a trailing space.

- Say what changed and where, or answer the question. Usually one sentence.
- Skip greetings, praise, apologies, thanks and sign-offs.
- Don't repeat the comment. Give a concrete reason for pushing back.
- Use backticks for identifiers and link paths per the PR body conventions.

Examples

- `**[Written by Claude]** Fixed in abc123. We check for nil before reading the field.`
- `**[Written by Claude]** The caller already checks the bounds.`

### Posting mechanics

The [REST reply endpoint](https://docs.github.com/en/rest/pulls/comments#create-a-reply-for-a-review-comment)
publishes immediately. It has no pending option. Never use it for a human
draft. Only new inline comments can go into a new pending review.

### Setup

```bash
HEAD_SHA=$(gh api repos/$OWNER/$REPO/pulls/$PR --jq .head.sha)
gh api --paginate repos/$OWNER/$REPO/pulls/$PR/reviews \
  --jq '.[] | select(.state=="PENDING") | {id, author: .user.login}'
```

Check for our existing pending review. Leave it intact. REST can't append
drafts to it. Keep further drafts local and tell the user.

### New comment on a diff line

Only for brand-new findings when no review is pending. Verify the SHA and
each diff line. Use RIGHT for added or context lines and LEFT for deletions.
Send all findings together. Pipe JSON via `--input -` and omit `event`.

```bash
jq -n --arg sha "$HEAD_SHA" --arg body "$COMMENT" \
  '{commit_id:$sha, body:"", comments:[
    {path:"path/to/file.go",line:42,side:"RIGHT",body:$body}
  ]}' | gh api -X POST repos/$OWNER/$REPO/pulls/$PR/reviews --input -
```

### Reply to an existing comment

Save the human reply text and thread URL in `action_items.md` or the calling
skill's local report. Don't open a duplicate inline thread. Mark it drafted
so the same comment doesn't trigger another fix on the next poll.

### Verify pending state

```bash
gh api --paginate repos/$OWNER/$REPO/pulls/$PR/reviews \
  --jq '.[] | select(.state=="PENDING") | {id,submitted_at}'
```

Confirm the returned review ID is pending with `submitted_at: null`.
On any error, stop and surface it. Never retry as a published comment.

### Do NOT submit

The user submits. Never send `event` or call the submission endpoint.

## 8. Final report

Group checks and comments by root cause. List the sources under each fix,
unrelated failures with the suggested next step and any open questions.

```
PR #$PR - N items addressed (M root causes)
[fixed] <change> - <checks and comments>
[deferred] <unrelated check> - <cause and suggestion>
[pending input] @<author> on <path>:<line> - <question>
```

Give Codex's final stance (👍, 👀 or N open comments). Include local reply
drafts with their links. Say which comments, if any, are pending on GitHub.

## Checklist

- [ ] Repo, PR, checkout, SHA and base verified.
- [ ] Conflicts handled before fixes.
- [ ] Checklist covers both CI sources and every open thread.
- [ ] Unrelated failures reported and ambiguous decisions escalated.
- [ ] Service checks passed and fixes pushed before replies.
- [ ] Bot findings handled and prefixed human drafts kept private.
- [ ] Codex checked on the latest head.
- [ ] Report grouped by cause with draft locations.
