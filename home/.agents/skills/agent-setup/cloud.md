# Cloud agents

Read 2026-12-21.

## Bootstrap

Attach `dotfiles` to the environment like any other repo, so sessions can also
change it. Then the setup script is:

```sh
d=$(find / -maxdepth 4 -path '*/dotfiles/dev/cloud-bootstrap.sh' -not -path '/proc/*' 2>/dev/null | head -1)
if [ -z "$d" ]; then
  git clone --depth 1 https://github.com/bayov/dotfiles ~/dotfiles && d=~/dotfiles/dev/cloud-bootstrap.sh
fi
[ -n "$d" ] && bash "$d"
echo "setup ran in $(pwd)"
exit 0
```

It finds the attached dotfiles, or clones it when it isn't attached. A failing
setup script stops sessions from starting, so it always exits 0.

It does this:

- links the global instructions to `~/.claude/CLAUDE.md` and
  `~/.codex/AGENTS.md`
- links personal skills to `~/.agents/skills`, and into the skills folder of
  every other attached repo, hidden from `git status`
- points `vcs/ops` at `git/`
- installs `gh` and `pup` from their GitHub releases, checksum checked
- runs `agent-doctor --where cloud`, which only reports
- clones one private repo over SSH, when `DEPLOY_REPO` and `DEPLOY_KEY_B64` are
  set (see below)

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
- **Private repo the app can't reach:** use a deploy key (an SSH key for that
  one repo):
  1. `ssh-keygen -t ed25519 -N '' -f key`, then add `key.pub` to the repo with
     write access:
     `gh api repos/<owner>/<repo>/keys -f title=claude-cloud -f key="$(cat key.pub)" -F read_only=false`.
  2. Add env vars `DEPLOY_REPO=<owner>/<repo>` and
     `DEPLOY_KEY_B64=<base64 of key, one line>`. Copy it with
     `base64 < key | tr -d '\n' | pbcopy` so it never shows on screen.
  3. The bootstrap clones it to `~/<repo>` and links skills into it.
  - Env vars aren't secret, so any session can read the key. It only works for
    that repo. Revoke it in the repo's Settings > Deploy keys.
- **Network:** Full (our choice, so no domain list to keep up). Limited with
  "Allow package managers" also works: its default list already has GitHub,
  including release downloads, and `api.datadoghq.com` would need adding.
- **GitHub:** through a proxy, for the repos attached to the session.
  Cloning an unattached repo (even public) may fail, so attach it if
  `git clone` is refused. `gh` is preinstalled and needs no login.
- **No GitHub GraphQL:** `gh pr` and `gh issue` return 403. The `vcs` git skill
  uses REST only.
- **Setup script:** runs as root on Ubuntu 24.04, once. The result is cached for
  about 2 days, and only when the script takes under about 5 minutes.
- **Network secrets:** add a secret with its allowed hosts and header (for
  example `DD-API-KEY` for `api.datadoghq.com`). The proxy adds the header.
  Programs never see the value, and env vars don't hold it. In the setup
  script, prefix a command that needs it with `with-network-secrets`.
- **Env vars:** not secret.

### Using it

- Start from the terminal: `claude --cloud "<prompt>"` (one repo).
- Bring a session back to local: `claude --teleport` or `/teleport`. Needs a
  clean working copy and the branch pushed.
- Scheduled tasks get all claude.ai connectors and push only `claude/...`
  branches. Set `AGENT_BRANCH_PREFIX=claude/` for them.
- Usage counts against the same plan as local.

## Codex cloud

Docs: [cloud](https://learn.chatgpt.com/codex/cloud),
[environments](https://learn.chatgpt.com/codex/environments/cloud-environments).

- Connect GitHub at chatgpt.com/codex and add the repos.
- Environment:
  - Install script: the bootstrap, then the repo's dependencies.
  - Network: package managers plus the domains the CLIs need.
  - HTTP secrets: the proxy swaps a placeholder for the real value.
- Repo skills load. Whether `AGENTS.md`, connectors and MCP work there is
  **unverified**.
- Shares the CLI's budget. Cloud tasks may cost more.
