---
name: cm
description: Commit local changes and push them straight to main, for personal repos that don't use PRs.
disable-model-invocation: true
---

# Commit and push to main

For my personal repos, where I push straight to `main` without a PR. Work repos
always go through PRs (see the `vcs` skill), so never run this there.

## 1. Check the repo

Allowed repos, by origin remote:

- `bayov/dotfiles`
- `hagai-akibayov_catonian/notes`

Check origin per [Repo owner and name](../vcs/ops/basics.md#repo-owner-and-name).

When the origin is anything else, stop and ask me before going further. Don't
add a repo to this list on your own.

## 2. Pick what goes in

Check status and local commits per [Inspect](../vcs/ops/basics.md#inspect).

- When I name files or a topic ("cm the config edits"), commit only those
  paths. Everything else stays in the working copy.
- When I don't, commit everything. But first check the list for things that
  look like machine state or junk (caches, sync folders, `.trash`, secrets,
  huge generated dirs). Ask me about those instead of committing them.
- When the changes are clearly unrelated to each other, make one commit per
  topic.
- Earlier local commits ahead of trunk get pushed too, so mention them.

## 3. Write the message

Match the last 15 trunk subjects per [Inspect](../vcs/ops/basics.md#inspect).

One line, imperative, 72 chars or less, plain ASCII (no em dashes).

## 4. Commit and push

Follow [Commit and push to main](../vcs/ops/cm.md) for the selected paths.

The push must be a fast-forward. When it's rejected, or the rebase has
conflicts, stop and tell me. Never force-push.

## 5. Report

One line: the commit message and that `main` is pushed. Mention anything left
uncommitted.
