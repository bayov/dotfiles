# Implement a stack

## Position

Follow [Pushing](basics.md#pushing). Start clean. Use `origin/$TRUNK` or
the blocking PR's local branch at its remote tip. Run `git switch --detach {base}`
unless already detached there. Confirm the base and SHA in one line.

## Publish

Follow [new-pr.md](new-pr.md) to resolve `.task-reference`, create the branch
and open the PR against the given base. Follow [stack.md](stack.md) for
dependent tasks. Return the branch and URL. Refresh descriptions after the build.

## Restack

If the tip changed, follow [rebase.md](rebase.md) §2 to replay descendants
from the old tip onto the new one. Skip any already restacked. Report
branches pushed and conflicts.
