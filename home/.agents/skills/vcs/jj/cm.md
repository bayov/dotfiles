# Commit and push to main

Follow [cm](../../cm/SKILL.md) for repo, selection and message rules.
[Commit](basics.md#commit) each topic separately. Then push once.

```bash
jj git fetch
jj rebase -b @- -d 'main@origin'      # only when main@origin moved past our base
jj bookmark set main -r @-
jj git push -b main
```

Stop and report any rebase conflicts before pushing. The push must be a
fast-forward. Stop on rejection. Never force-push.
