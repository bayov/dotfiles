# Cloud agents

Read 2026-12-21.

## Bootstrap

Attach `dotfiles` to the environment like any other repo, so sessions can also
change it. Then the setup script is:

```sh
d=$(find / -maxdepth 4 -path '*dotfiles/dev/cloud-bootstrap.sh' -not -path '/proc/*' 2>/dev/null | head -1)
if [ -z "$d" ]; then
  dst=~/dotfiles; [ -w ~ ] || dst=/workspace/.dotfiles
  git clone --depth 1 https://github.com/bayov/dotfiles "$dst" && d="$dst/dev/cloud-bootstrap.sh"
fi
[ -n "$d" ] && git -C "${d%/dev/cloud-bootstrap.sh}" pull -q --ff-only
[ -n "$d" ] && bash "$d"
echo "setup ran in $(pwd)"
exit 0
```

It finds the attached dotfiles, or clones it when it isn't attached. The
pattern has no `/` before `dotfiles`, so it also finds `/workspace/.dotfiles`.
Codex keeps `/workspace` between installs, so the pull matters: without it the
bootstrap from the first install keeps running. A failing
setup script stops sessions from starting, so it always exits 0. In Codex,
wrap it in `( ... ) || true` above the repo setup, and run the bootstrap with
`AGENT_BIN=<a folder on the agent's PATH>`.

It does this:

- links the shared global instructions to `~/.claude/CLAUDE.md` and
  `~/.codex/AGENTS.md` (not `AGENTS.local.md`, which is local-only)
- links personal skills, minus `local_only_skills`, to `~/.agents/skills`,
  `~/.claude/skills` and the skills folder of every other attached repo, hidden
  from `git status`
- points `vcs/ops` at `git/`
- installs `gh` and `pup` from their GitHub releases, checksum checked, and
  links `lq` from dotfiles (it needs `jq`)
- runs `agent-doctor --where cloud`, which only reports

It links only agent files, because the VM has its own shell setup.

## Claude Code cloud

Docs: [environments](https://code.claude.com/docs/en/cloud-environments.md),
[sessions](https://code.claude.com/docs/en/claude-code-on-the-web.md).

### What a session reads

- `~/.claude/CLAUDE.md` written by the setup script: yes. Check with
  `/context`, under memory files.
- `~/.claude/skills`: **no**. Only the repo's `.claude/skills` and skills
  enabled on claude.ai. That's why the bootstrap links personal skills into
  the repo.
- The repo's `CLAUDE.md`, `.claude/` settings, hooks and `.mcp.json`.

### Environment (claude.ai/code)

- **Repos:** pick them in the repo selector. A session can have several.
  Claude acts as the one GitHub account you connected, and sees only its repos.
  When that's a company-managed (EMU) account, repos on personal accounts are
  out of reach, and installing the app on the managed account's own repos can
  be blocked (404). `/web-setup` (send your `gh` login instead) only exists
  when the org turned on Quick setup. Without either, use
  `claude --remote-control` to drive a local session from claude.ai.
- **Remote Control:** `claude remote-control` on the laptop lets claude.ai start
  sessions there, while the process runs and the laptop is on. It stops after
  about 10 minutes offline. A cloud session can't start a local session or
  send it work. Only a local session can message a cloud one, and the cloud
  session can't reply.
- **No SSH:** outbound traffic goes through an HTTPS proxy, and GitHub's SSH
  port is blocked even with Full network. So deploy keys can't reach repos the
  app doesn't cover. Don't tunnel SSH over port 443: it gets around the proxy
  that limits sessions to their approved repos.
- **Network:** Full (our choice, so no domain list to keep up). Limited with
  "Allow package managers" also works: its default list already has GitHub,
  including release downloads, and `api.datadoghq.com` would need adding.
- **GitHub:** through a proxy, for the repos attached to the session.
  Cloning an unattached repo (even public) may fail, so attach it if
  `git clone` is refused. `gh` is preinstalled and needs no login.
- **No GitHub GraphQL:** `gh pr` and `gh issue` return 403, so the `vcs` git
  skill uses REST. The 403 text lists routes that Claude's GitHub proxy adds
  for what REST can't do. They only exist in Claude cloud, all under
  `repos/{owner}/{repo}/pulls/{n}/ccr/`:
  - `GET review_threads`, `POST comments/{comment_id}/resolve` and
    `/unresolve`. Tested 2026-12-30. They take the numeric comment ID, not the
    GraphQL thread ID.
  - `PUT` or `DELETE auto_merge`, `POST ready_for_review` and
    `POST convert_to_draft`. **Unverified**.
- **Setup script:** runs as root on Ubuntu 24.04, once. The result is cached for
  about 2 days, and only when the script takes under about 5 minutes.
- **Network secrets:** add a secret with its allowed hosts and header (for
  example `DD-API-KEY` for `api.datadoghq.com`). The proxy adds the header.
  Programs never see the value, and env vars don't hold it. In the setup
  script, prefix a command that needs it with `with-network-secrets`.
  Tested 2026-12-23: the proxy replaces a placeholder value in the same header
  and adds the header when it's missing. Only one secret is sent per host, so a
  service that needs two headers (Datadog API key plus app key) needs a single
  token instead (a Datadog PAT as `Authorization: Bearer`).
- **Env vars:** not secret.

### Using it

- Start from the terminal: `claude --cloud "<prompt>"` (one repo).
- Connectors: a session started at claude.ai/code gets the ones switched on
  under "+" > Plugins, as `mcp__<Name>__*` (Slack, Atlassian, Microsoft 365).
  Two sessions started with `claude --cloud` got none of them (seen 2026-12-30),
  so start from the web page when the task needs one.
- Bring a session back to local: `claude --teleport` or `/teleport`. Needs a
  clean working copy and the branch pushed.
- Scheduled tasks get all claude.ai connectors and push only `claude/...`
  branches. Set `AGENT_BRANCH_PREFIX=claude/` for them.
- Usage counts against the same plan as local.

### Driving cloud sessions from a script

Read 2026-12-27 from the docs. Start, follow-up and reading back were tested
2026-12-30 on haka. Useful for an orchestrator that isn't Claude, like a dot.

- Start: `claude --cloud "<task>"` makes a session on the current repo and
  branch, so check out a pushed branch first. It prints the session id and URL
  after about 4 seconds. It needs a terminal: with `-p` it fails with "--cloud
  cannot be combined with --print". A script can give it a pseudo-terminal
  (Python `pty`). `--environment` only takes self-hosted environments
  (`ccpool_...`).
  - It starts from GitHub only when the Claude GitHub app is installed on the
    repo. Otherwise it asks "Upload this repository to Anthropic?", which sends
    the full history and uncommitted changes to tracked files. Say no. Seen
    2026-12-30 with a repo the app can't be installed on, from a clean clone on
    a pushed branch. A detached HEAD (jj) wasn't tested apart from this.
  - A git clone also asks to trust the folder the first time, even under a
    trusted parent (see [local.md](local.md)). The user answers that prompt.
- Start from this Desktop app: its `start_session` tool with target cloud only
  works while the app window is on screen.
- Start without the laptop: a routine with an API trigger. `POST
  https://api.anthropic.com/v1/claude_code/routines/<trig_id>/fire` with
  `Authorization: Bearer <token>` and `anthropic-beta:
  experimental-cc-routine-2026-04-01`, optional body `{"text": "..."}`. The
  reply has the new session's id and URL. The token shows once. Research
  preview. [Routines](https://code.claude.com/docs/en/routines.md).
- Follow up: `claude -p "<msg>" --cloud <session id or URL>` queues one message
  and exits. `--output-format json` returns `{ok, session_id, url}`. That says
  the message was queued, not what Claude answered. `--resume`
  doesn't reach cloud sessions.
- List sessions or read a transcript: no CLI or API. Only claude.ai/code, the
  apps, `claude --teleport` (pulls the session into a local checkout), or the
  Desktop app's own session tools.
- Claude in Slack and the `@claude` GitHub Action don't start cloud sessions.
- Remote Control sessions can only be driven from claude.ai and the Claude apps.

## Codex cloud

Docs: [cloud](https://learn.chatgpt.com/codex/cloud),
[environments](https://learn.chatgpt.com/codex/environments/cloud-environments).

- Connect GitHub at chatgpt.com/codex and add the repos.
- Environment:
  - Install script: the bootstrap, then the repo's dependencies.
  - Network: package managers plus the domains the CLIs need.
  - HTTP secrets: the proxy swaps a placeholder for the real value.
- GitHub: Codex sets `GH_TOKEN` for the managed account. `gh` REST, GraphQL
  (`gh pr list`) and `git push` all work, unlike Claude cloud (2026-12-23).
- Apps connected in ChatGPT reach cloud chats as `mcp__codex_apps__*`. Slack,
  Atlassian and Outlook work (2026-12-30). Other MCP servers there are **unverified**.
- Environment `haka` (2026-12-31): `haka` and `frontend`, unrestricted network,
  HTTP secret `DD_ACCESS_TOKEN` (the Datadog PAT, domain `api.datadoghq.com`)
  and env `DD_SITE`. The program gets a placeholder in the env var with the
  secret's key, and the proxy swaps in the real value.
- `repository_access_denied` at chat start means Codex can't open one of the
  environment's repos. Then no command runs at all, but connected apps still
  work. Look for "Unknown repository" in Settings > Codex Cloud > the
  environment. Seen on `haka` 2026-12-31 for `haka-infra` and `haka-gitops`,
  which the user's own GitHub account can still open. We removed both from the
  environment, and it started again right after Save.
- The environment's Repositories > Manage picker lists every repo that Codex's
  GitHub app covers. For `cato-aisecurity` that's only `haka` (2026-12-31). Only
  an org admin can add more, in the org's GitHub settings, under GitHub Apps.
- Settings > Codex Cloud > Personal vault holds your own env vars and network
  secrets for all cloud environments (seen 2026-12-31, not used yet).
- Creating an environment starts a setup chat that drafts an install script
  and startup instructions. Review its draft before "Save and publish". Edits
  in the side panel conflict with an unsaved draft, so publish or discard first.
- Inside a chat the home folder is read-only and only `/workspace` is
  writable. The automatic approval reviewer refuses to rerun setup with more
  access.
- `/workspace/.agents`, `.codex`, `.git` and `.aws` are read-only mounts, on
  purpose. Skills register only at chat start, from the folder the chat starts
  in (`/workspace`), so repo and personal skills don't register. The bootstrap
  writes `/workspace/AGENTS.md` (global instructions plus a list of personal
  and repo skills with their SKILL.md paths), and that file does load.
  Slash-only skills are listed by name only, to keep it short.
- Plain "Save" in the environment page doesn't rerun the install. Use "..." >
  "Continue setup", let the setup chat rerun the install, then "Save and
  publish". `/workspace` stays between installs. Tell the chat to run the script
  in place and that it may update `/workspace/.dotfiles`. Told to "change nothing
  in the repositories", it ran from temporary copies instead (2026-12-31).
- The Start skill reaches the setup chat. A normal chat didn't see it (2026-12-23),
  so it holds no instructions the agent must follow. Put those in
  `/workspace/AGENTS.md`.
- pup is in `/workspace/.onboarding/bin` (`AGENT_BIN`), which isn't on PATH.
  The generated `/workspace/AGENTS.md` tells the agent to add it. Tested: a
  fresh chat asked only for a Datadog query found pup and answered (2026-12-23).
- Shares the CLI's budget. Cloud tasks may cost more.
