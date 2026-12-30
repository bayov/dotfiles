# Codex reviews

`chatgpt-codex-connector[bot]` reviews a ready PR when it opens, when it leaves
draft, and on most pushes. It skips [drafts](basics.md#drafts), so don't wait
for it there.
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

- Fixed and pushed → react 👍, reply with the fix SHA and resolve the thread.
  The reply makes our comment last so the next poll can see the finding was
  handled.
- Wrong or intentionally left alone → publish one short reason immediately
  and resolve the thread.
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
# Fixed or dismissed: resolve the thread
if [ "${CLAUDE_CODE_REMOTE:-}" = true ]; then
  # Claude cloud blocks GraphQL. Its GitHub proxy has this route instead.
  gh api -X POST repos/$OWNER/$REPO/pulls/$PR/ccr/comments/$ID/resolve
else
  THREAD=$(gh api graphql --paginate -f owner="$OWNER" -f repo="$REPO" -F pr="$PR" -f query='
    query($owner:String!,$repo:String!,$pr:Int!,$endCursor:String){
      repository(owner:$owner,name:$repo){pullRequest(number:$pr){
        reviewThreads(first:100,after:$endCursor){
          pageInfo{hasNextPage endCursor}
          nodes{id isResolved comments(first:1){nodes{databaseId}}}}}}}' \
    --jq ".data.repository.pullRequest.reviewThreads.nodes[]
          | select(.comments.nodes[0].databaseId == $ID) | .id")
  gh api graphql -f t="$THREAD" -f query='
    mutation($t:ID!){resolveReviewThread(input:{threadId:$t}){thread{isResolved}}}'
fi
```
