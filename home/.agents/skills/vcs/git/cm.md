# Commit and push to main

Follow [cm](../../cm/SKILL.md). Stop if restricted to prefixed branches.
[Commit](basics.md#commit) each topic separately.

```bash
git fetch origin
git rebase --autostash origin/main   # only if main advanced past our base
git push origin HEAD:main
```

Stop before pushing on any conflict, including restored edits.
Fast-forward only. Stop on rejection.
