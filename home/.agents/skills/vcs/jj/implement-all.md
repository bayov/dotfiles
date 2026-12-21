# Implement a stack

## Position

Follow [Pushing](basics.md#pushing). Use `trunk()` for trunk or the blocking
PR's bookmark for `{base}`. Run `jj new {base}` unless `@` is already an empty
commit whose parent is `{base}`. Confirm `@`'s parent in one line.

## Publish

Open [a new PR](new-pr.md) from the working copy. Resolve `.task-reference`
and use the given base. For dependent tasks follow [stack.md](stack.md).
Return the bookmark name and PR URL. Refresh stack descriptions after the build.

## Restack

If babysitting pushed commits, restack the non-merged descendants onto the
updated bookmark per [rebase.md](rebase.md) §2. Resolve conflicts per §3.
Push each rebased bookmark. Report bookmarks pushed and any conflicts.
