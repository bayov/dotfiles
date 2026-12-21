# Codex reviews

`chatgpt-codex-connector[bot]` reviews on open and every push.
Read two signals for the current commit.

- The bot's PR issue reaction is 👀 (`eyes`) while reviewing and 👍 (`+1`)
  when it finds nothing. A clean review may have no comment.
- A `COMMENTED` review starting with `### 💡 Codex Review` names the
  reviewed commit. Look for inline findings with P1, P2 or P3 badges.

```bash
HEAD_SHA=$(gh api repos/$OWNER/$REPO/pulls/$PR --jq .head.sha)
gh api --paginate repos/$OWNER/$REPO/issues/$PR/reactions \
  --jq '.[] | select(.user.login=="chatgpt-codex-connector[bot]") |
        {id, content, created_at}'
gh api --paginate repos/$OWNER/$REPO/pulls/$PR/reviews \
  --jq '.[] | select(.user.login=="chatgpt-codex-connector[bot]") |
        {state, commit_id, submitted_at, body: .body[0:40]}'
```

Require both before declaring HEAD clean.

1. Review finished on this SHA. Wait out 👀. Accept a fresh 👍 or a review
   with `commit_id == $HEAD_SHA`. Reactions have no SHA. Record reaction IDs
   before pushing and wait for a new verdict. An old review or stale 👍
   doesn't count. When unsure, poll again.
2. No open bot threads in the full [blocker list](fix-pr.md#5-collect-blockers).
   Check all authors every time. A current review can have findings.
   Even a fresh 👍 can't dismiss earlier threads.

If HEAD changes, start over with the new SHA.

## Closing a codex comment

Judge the finding yourself. These actions apply only to bot findings.
If a human has joined the discussion, keep their reply private per
[fix-pr.md](fix-pr.md) §7.

- Fixed and pushed → react 👍 and reply with the fix SHA. The reply makes
  our comment last so the next poll can see the finding was handled.
- Wrong or intentionally left alone → publish one short reason immediately.
  For example, `**[Written by Claude]** The caller already checks the bounds.`
- Ambiguous or beyond the scope gate → stop and ask the user.

Use the root comment's numeric `ID`. Follow
[Reply conventions](fix-pr.md#reply-conventions) for every reply.
Check for new comments before posting. Don't repeat an existing response.

```bash
# Fixed only
gh api repos/$OWNER/$REPO/pulls/comments/$ID/reactions -f content='+1'
# Fixed or dismissed
gh api repos/$OWNER/$REPO/pulls/$PR/comments/$ID/replies -f body="$REPLY"
```
