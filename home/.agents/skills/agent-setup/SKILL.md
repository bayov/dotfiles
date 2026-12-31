---
name: agent-setup
description: Use whenever the agent setup changes. That means integrating a new service or tool ("integrate X", "set up Slack"), adding or changing a CLI, token, API key, secret or network secret ("add a token"), a skill ("new skill"), AGENTS.md, CLAUDE.md or global instructions, an MCP server, plugin, connector or hook, or a cloud environment (setup script, env vars, secrets). Also use to set up, check or compare any agent (Claude Code, Codex or Cursor, local or cloud, and proactive agents like OpenAI dots or Claude Duet). It keeps Claude Code and Codex, local and cloud, in sync through `config/agents.toml`, so any workflow runs from any of them.
---

# Agent setup

Every agent (local, cloud or proactive) should get the same shared
instructions and skills, and only the MCP servers, plugins and connectors we
chose for it. Local agents also get the local-only instructions and skills (the
`ws` clone pool), and cloud agents don't.

## Which agents we use

Claude Code on the Mac, Claude Code cloud, and Codex cloud with Dot. Codex on
the Mac is archived (2026-12-31): its config stays in the repo, but don't set
anything up for it.

[access.md](access.md) has a table of every repo, integration and CLI, and which
agents can use it. Read it before you say what an agent can or can't do.

## Keep them in sync

Every change goes to each agent we use, or `agents.toml` says why one is left
out (for example, prod creds stay local). Then test it in each environment it
applies to, and update [access.md](access.md).

## The files

All paths are in `~/dotfiles`.

- `config/agents.toml`: what each agent gets. This is the source of truth.
- `dev/agent-doctor.py`: checks the live setup against `agents.toml`. It never
  changes anything. `--agent <name>` checks one agent. `--live` also sends a
  test prompt to each local agent, which costs tokens.
- `dev/cloud-bootstrap.sh`: sets up a cloud VM, then runs `agent-doctor`.
- `config/AGENTS.md`: the global instructions, for every agent.
- `config/AGENTS.local.md`: extra instructions for local agents only (the `ws`
  clone pool). Claude imports it from `home/.claude/CLAUDE.md`. Codex has a
  copy in `config.toml`'s `developer_instructions`. After editing it, copy it
  there too (`agent-doctor` reports when they differ). Cloud-only rules don't
  go in the shared file. Only Codex cloud has a generated instructions file
  (the bootstrap writes `/workspace/AGENTS.md`), so Claude cloud would need one
  too.
- `home/.agents/skills`: personal skills. `~/.agents/skills` (Codex) links the
  whole folder. `~/.claude/skills` links each skill on its own, so the skills
  Claude syncs from claude.ai stay out of Codex. After adding a skill, run
  `dev/link.py`.
- `home/.claude/settings.cato.json`, `home/.codex/config.toml`: agent settings.
- `cato_skills` in `agents.toml`: skills from the private notes vault (the prod
  ones) that Cato machines link into `~/.claude/skills` and `~/.codex/skills`
  through `home/.claude/.link.toml` (tag `cato`), so they work in any folder.
  Home machines skip them. Skills that hold internal details go in the vault,
  not in this public repo.

## Making a change

Do as much as you can yourself, and test it yourself. Hand the user only what
needs them.

1. Edit `config/agents.toml` first, so it says what the agent should get.
2. Make the real change:
   - Local settings files: edit them directly.
   - Settings that live in a web app (claude.ai cloud environments, connectors,
     chatgpt.com/codex, GitHub app installs): drive the browser with Claude in
     Chrome (load the `claude-in-chrome` skill). Read the page, make the change,
     and screenshot the result.
   - Test cloud setups by starting or using a cloud session in the browser,
     sending it the check prompt, and reading its answer.
   - Before you change a setting in a web app, tell the user what you'll change,
     and wait for a yes.
3. Run `/opt/homebrew/bin/python3 ~/dotfiles/dev/agent-doctor.py` and fix what
   it reports. It needs Python 3.11 or newer for `tomllib`, and the system
   `python3` on macOS is 3.9. In cloud the bootstrap runs it with `python3`.
4. When access changed, update [access.md](access.md). When you learned a new
   vendor fact, update the matching file below.
5. Commit and push dotfiles when the user has said to do that proactively.
   Otherwise they run `/cm`.

Leave these to the user: logging in, approving permission or OAuth prompts,
and typing any secret (API keys, tokens, private keys). For a secret, put it in
their clipboard (`pbcopy`) without printing it, and tell them where to paste
it.

## Checklist for a new agent

1. **Global instructions:** point it at `config/AGENTS.md`. Local agents also
   get `config/AGENTS.local.md`. Keep local-only or cloud-only rules out of the
   shared file, and local-only skills in `local_only_skills` in `agents.toml`.
2. **Repo instructions:** repos use `AGENTS.md`. Some dirs only have
   `CLAUDE.md`, so set a fallback when the agent supports one.
3. **Skills:** personal ones plus the repo's own (`.agents/skills`). A skill
   with `disable-model-invocation: true` (slash-only in Claude) also needs
   `agents/openai.yaml` with `policy.allow_implicit_invocation: false`, or
   Codex may start it by itself.
4. **git:** agents use git everywhere (decided 2026-12-25, they need fewer
   instructions than with jj). The `vcs` skill still has both, and the
   `.agent-vcs` file in dotfiles picks which one `vcs/ops` points at. After
   changing it, run `dev/link.py --force`. Locally, each task works in a full
   git clone leased with `ws new` (Claude's `EnterWorktree` calls it through a
   hook) and released with the `done` skill, per `config/AGENTS.local.md`. A
   daily launchd job runs `ws sweep`.
5. **Claude-only tools:** skills that use `Agent` or `SendMessage` need neutral
   wording before other agents can run them.
6. **CLIs over MCP:** a logged-in CLI costs no context. Add an MCP server only
   when there's no CLI.
7. **Trust and network:** trust the repo dirs and allow network for `gh` and
   package managers. In cloud, allow only the domains the CLIs need.
8. **Model:** set it explicitly and test it. Model lists are unreliable. Start
   cheap and raise effort per task.
9. **Budget:** know which allowance it uses.
10. **Test:** run `agent-doctor`, then one cheap prompt (skill count, one skill
    name, first heading of the global instructions).

## CLIs

| CLI | Local | Cloud |
|---|---|---|
| `git`, `gh` | logged in | `gh` installed by bootstrap. Auth from the platform's GitHub integration. |
| `jj` | the user only, agents use git | not used |
| `ws` | leases pool clones in `~/workspaces/pool` | not used, each session has its own clone |
| `pup` (Datadog) | Personal Access Token from the keychain item `datadog-pat`, exported as `DD_ACCESS_TOKEN` by fish. Expires yearly. Fallback: `pup auth login`, kept in `~/.config/pup` so the Codex sandbox can read it | The same PAT as a network secret (`Authorization: Bearer`, host `api.datadoghq.com`). Env vars `DD_SITE=datadoghq.com` and `DD_ACCESS_TOKEN=proxy-injected`, so pup sends the header |
| `lq` (Linear) | Token in `~/.config/linear` | Claude: network secret on `api.linear.app` (header `Authorization`, empty prefix, because Linear wants the raw key) plus env `LINEAR_API_KEY=proxy-injected`. Codex: HTTP secret `LINEAR_API_KEY` for `api.linear.app` |
| `terraform` | installed | Codex: installed by the environment's install script, without prod credentials, so `fmt` and `validate` only. Claude: our bootstrap doesn't install it |
| `aws`, `kubectl`, `helm`, `psql` | prod access | **never**. Prod creds stay local. |

### Jira

Jira has no CLI here (checked 2026-12-30). Claude reads it through the claude.ai
Atlassian connector, and Codex through the Atlassian app in ChatGPT
(chatgpt.com/plugins). Each login covers local and cloud.

- `acli` says it will be deprecated in favour of `twg` (Teamwork Graph CLI).
- `twg` reads `TWG_USER`, `TWG_TOKEN` and `TWG_SITE`. `TWG_SITE` must be the
  cloud ID, because the hostname fails behind the Claude cloud proxy.
- `twg` needs an API token, and we can't create one.

Tool names: `mcp__claude_ai_Atlassian_MCP__*` in Claude local,
`mcp__Atlassian_MCP__*` in Claude cloud, `mcp__codex_apps__atlassian_*` in Codex.

## Per agent

Vendor facts, read from the docs on the date in each file. **Unverified** means
the docs didn't confirm it.

- [local.md](local.md): Claude Code, Codex CLI (archived), Cursor.
- [cloud.md](cloud.md): the bootstrap, Claude Code cloud, Codex cloud.
- [proactive.md](proactive.md): OpenAI dots, Claude Duet.
