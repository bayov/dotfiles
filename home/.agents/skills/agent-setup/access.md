# Who has access to what

Checked 2026-12-31. When access changes, update this file and the date in the
same commit.

- ✅ works, tested
- 🟡 set up or likely, not tested
- ❌ no access

Codex on the Mac is archived (2026-12-31), so it has no column.

## Repos

| Repo | Claude local | Claude cloud | Codex cloud | Dot |
|---|---|---|---|---|
| `haka` | ✅ | ✅ | ✅ | ✅ |
| `frontend` | ✅ | ✅ | ✅ | ✅ |
| `haka-infra` | ✅ | ✅ | ❌ needs a GitHub admin | ❌ same |
| `haka-gitops` | 🟡 no local clone | ✅ | ❌ needs a GitHub admin | ❌ same |
| `notes` | ✅ | ❌ | ❌ | ❌ |
| `dotfiles` | ✅ | read only | read only | ❌ |

Codex's GitHub app covers only `haka` in the `cato-aisecurity` org. An org admin
has to add the other two to the app, then we add them to the Codex environment
(see [cloud.md](cloud.md)).

## Integrations

| Integration | Claude local | Claude cloud | Codex cloud | Dot |
|---|---|---|---|---|
| Slack | ✅ | ✅ | ✅ | ✅ |
| Outlook mail and calendar | ✅ | ✅ | ✅ | ✅ |
| Jira | ✅ | ✅ | ✅ | ✅ |
| Browser | ✅ the user's Chrome | ❌ | ❌ | ✅ its own |

In Claude cloud, Slack, Outlook and Jira only work in sessions started at
claude.ai/code, not from the terminal.

Dot uses the ChatGPT account's connected apps (GitHub, Slack, Atlassian), so an
app connected there needs no setup in Dot. Tested reading only. Slack includes
DMs and private channels.

## CLIs

How each one logs in is in [SKILL.md](SKILL.md#clis).

| CLI | Claude local | Claude cloud | Codex cloud | Dot |
|---|---|---|---|---|
| `git`, `gh` | ✅ | ✅ REST only | ✅ | through its GitHub app |
| `pup` (Datadog) | ✅ | ✅ | ✅ | 🟡 the token works through Codex cloud |
| `lq` (Linear) | ✅ | ✅ | ✅ | ✅ through Codex cloud |
| `aws`, `kubectl`, production DB | ✅ | ❌ on purpose | ❌ on purpose | ❌ on purpose |
| `terraform` | 🟡 | ❌ | 🟡 installed, no prod credentials | ❌ |
| `ws` (repo clones) | ✅ | not needed | not needed | not needed |

## Instructions and skills

| | Claude local | Claude cloud | Codex cloud | Dot |
|---|---|---|---|---|
| Global instructions | ✅ | ✅ | ✅ | only its own short rule |
| Personal skills | ✅ | ✅ | ✅ | ❌ |
| Production skills | ✅ | ❌ on purpose | ❌ on purpose | ❌ on purpose |
