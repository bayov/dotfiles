# Babysit PR

Loop [fix-pr.md](fix-pr.md) on one PR until it is mergeable and
[Codex](codex-reviews.md) is clean. Resolve the repo and PR once per
fix-pr §§1-2. On a ready PR every push can start a new review, including
rebases.

## Done condition

Every cycle, read the current head and merge state.

```bash
gh api repos/$OWNER/$REPO/pulls/$PR \
  --jq '{state, merged, draft, sha: .head.sha, mergeable, mergeable_state}'
```

Fetch both CI sources, all threads and reviews per
[fix-pr.md](fix-pr.md#5-collect-blockers). Check [Codex](codex-reviews.md)
against that same SHA. Never filter the thread list by author before
checking it. Confirm the SHA hasn't changed before stopping.

- A [draft](basics.md#drafts) is never done. GitHub won't merge it and Codex
  won't review it. Get CI green and handle the comments first. Then mark it
  ready per basics and keep looping. If something there needs the user or a
  lower PR first, report that and stop.
- Done when `draft == false`, `mergeable == true`, `mergeable_state == "clean"`, CI is green,
  Codex finished on this head and no bot thread is open.
- 👀 or only an old verdict means wait. A `COMMENTED` review on HEAD
  can contain new findings. Read them before deciding.
- If `blocked` with green checks, no conflicts or bot findings and Codex
  clean, inspect the latest reviews per reviewer. If only human review or
  approval remains, report that and stop. Surface unknown blockers.
- If merged or closed, stop and report the state.

## Loop

1. Poll as above. Wait and retry on `null` mergeability or `unknown` state.
2. Act on blockers.
   - Conflicting (`mergeable == false` or `dirty`) or `behind` → [rebase](rebase.md)
     onto the actual base and resolve conflicts. Preserve the stack.
   - CI broken by this PR or new open comments → run [fix-pr.md](fix-pr.md)
     end to end. Remember drafted human replies by latest comment ID.
   - Infrastructure or unrelated failure → try one
     [recovery pass](#unrelated--flaky-ci).
   - Only Codex still reviewing → wait.
3. Wait for the next signal.
   - Poll checks and statuses at intervals. Act on the first failure
     immediately. Don't wait for unrelated jobs to finish.
   - On a ready PR, poll Codex until settled. After a long idle with no fresh reaction
     or review after a push, nudge once with
     `gh api repos/$OWNER/$REPO/issues/$PR/comments -f body='@codex review'`.
   - If waiting for humans, poll comments and mergeability at intervals.
     After a long idle, report the wait and stop.
4. Repeat. After every push, reread the SHA and require a fresh verdict.

## Unrelated / flaky CI

Examples include a missing artifact, registry errors, runner timeouts,
a dead test backend or a scan failing without findings. Check the diff
first. Try one recovery per unrelated check.

1. Behind base or stale against moved trunk → prefer a [rebase](rebase.md)
   and push. This refreshes CI and clears `behind`.
2. Otherwise rerun failed jobs once. If the workflow tears down its own
   infrastructure, rerun the entire workflow instead.

   ```bash
   gh api -X POST repos/$OWNER/$REPO/actions/runs/$RUN_ID/rerun-failed-jobs
   # Instead, for a fresh environment
   gh api -X POST repos/$OWNER/$REPO/actions/runs/$RUN_ID/rerun
   ```

   For a push-only check, follow [Pushing](basics.md#pushing) on the PR
   tip with a clean index. Run `git commit --allow-empty -m "Retry CI"`
   and push per [update-pr.md](update-pr.md).

Watch the new attempt and act on its first failure. If it recovers, resume
the loop. Don't repeat a failed recovery.

## Stop and surface (don't keep looping)

- Large refactor, behavior change, design call or sprawling edit → pause
  per fix-pr §6 and outline options.
- Ambiguous human or bot feedback → relay the question and wait.
- Same check red after two fix attempts → stop and show the log.
- Unrelated CI still failing after one recovery → leave it alone, finish
  other items and stop if it blocks merging.

## Replies and codex threads

Handle bot findings directly per [Codex reviews](codex-reviews.md).
Keep human drafts private per fix-pr §7. Never submit them.

## Output

Give one status line (mergeable and Codex clean, waiting on Codex,
waiting on a reviewer, paused with a question, or stopped with the check).
Then give the [fix-pr report](fix-pr.md#8-final-report) including Codex's
final stance.
