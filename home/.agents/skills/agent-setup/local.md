# Local agents

Read 2026-12-21.

## Claude Code

- `~/.claude` links to dotfiles: `CLAUDE.md`, `skills`, `settings.json`.
- `CLAUDE.md` is two `@~/dotfiles/...` import lines: the shared
  `config/AGENTS.md` and the local-only `config/AGENTS.local.md`. Tested
  2026-12-25 with `claude -p`: both load.
- Folders added with `--add-dir` or Desktop's Add folder don't load their
  `CLAUDE.md` (tested 2026-12-26). `CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD=1`
  turns that on. We leave it off on purpose, so only the main folder's
  instructions take up context.
- Folder trust is per git repo. Trusting `~/workspaces` covers its plain
  subfolders but not the clones inside it, so each clone asks once
  ([docs](https://code.claude.com/docs/en/permissions.md#project-allow-rules-and-workspace-trust),
  read 2026-12-27). There's no setting that trusts a whole tree of clones.
  `claude -p` never asks. `claude --bg` from a script fails with "Workspace not
  trusted" in an untrusted clone. Only the user grants trust.
- Plugins: `enabledPlugins` in `settings.cato.json`. IT-managed plugins come
  from `/Library/Application Support/ClaudeCode/`.
- Effort: `modelSettings.<model>.effortLevel` in user settings. The top-level
  `effortLevel` is ignored there for the 5.5 models and newer (read 2026-12-30).
- `~/.claude/agents/explore.md` replaces the built-in Explore agent, to run
  searches on Haiku (tested 2026-12-30).
- A skill with `context: fork` runs as a subagent on its own `model`. It can't
  see the conversation or ask questions, so only use it for skills that report
  back. `background: false` makes the session wait for the answer.
- MCP servers: `claude mcp add|remove <name> -s user|local|project`. Local and
  user scope live in `~/.claude.json`, project scope in the repo's `.mcp.json`.
- claude.ai plugins and connectors sync from the account into
  `~/.claude/plugins/synced/`. Turn them on or off at claude.ai.
- A connector can also be off for one folder: `disabledMcpServers` under that
  folder in `~/.claude.json`. `claude mcp list` then says "Disabled for this
  project". Run it in the folder you're checking.

## Codex CLI

**Archived 2026-12-31.** Locally we only use Claude. To bring it back, remove
`status` from `[agents.codex-local]` in `config/agents.toml`, run
`agent-doctor`, and give it a column in [access.md](access.md).

- Update with `npm i -g @openai/codex`. Log in with `codex login`.
- `~/.codex` links to dotfiles. Only `AGENTS.md`, `config.toml`, `rules/` and
  `hooks.json` are tracked. In `rules/`, only `cc-session.rules`.
- `developer_instructions` in `config.toml` adds instructions after
  `AGENTS.md`. We use it for the local-only `config/AGENTS.local.md`, because
  Codex can't include a file. Check with `codex debug prompt-input`.
- `--add-dir` only makes a folder writable. Its `AGENTS.md` doesn't load
  (tested 2026-12-26), and there's no switch for it. We keep it that way.
- Model: `gpt-6.3-astra` at `high`. `-p <name>`
  layers `~/.codex/<name>.config.toml` on top of `config.toml`. An old CLI only offers older models and rejects newer ones with "model_not_in_accessible_catalog", so update it first (`npm i -g @openai/codex`). 0.154 lacked 6.3, and 0.180 has it (2026-12-23).
  Test a model with a one-line `codex exec` before using it.
- `project_doc_fallback_filenames = ["CLAUDE.md"]` reads `CLAUDE.md` when a dir
  has no `AGENTS.md`.
- Trust each repo dir with `[projects."<path>"] trust_level = "trusted"`.
- `[sandbox_workspace_write] network_access = true` lets `gh` and package
  managers reach the network.
- Plugins: `[plugins."<id>"] enabled = true|false`.
- MCP servers: `[mcp_servers.<name>]`, log in with `codex mcp login <name>`.
- Hooks: `hooks.json`, same format as Claude's. Approve new ones with `/hooks`.
- Skills: `~/.agents/skills` plus the repo's `.agents/skills`.
- Cheaper subagents: `agents.default_subagent_model` and
  `agents.default_subagent_reasoning_effort`. Custom agents go in
  `~/.codex/agents/*.toml`.
- `--strict-config` rejects unknown setting names, so use it to check an edit.
- `codex exec "<prompt>"` from a script waits on stdin forever unless you add
  `</dev/null`.
- Headless: `codex exec -m <model> -s workspace-write -C <dir> -c model_reasoning_effort=<level> -o <file> - < prompt.md`.
- The `ultrafast_mode` startup warning is harmless.

## Cursor

The docs now redirect to xAI's docs, so all of this is **unverified**.

- CLI `agent` (installed by `cursor.com/install`): `agent login`, headless
  `agent -p`.
- Reads `AGENTS.md`, and skills from `.agents/skills`, `.cursor/skills`,
  `.claude/skills` and `.codex/skills`.
- User rules exist only in the settings UI, so paste both `config/AGENTS.md`
  and `config/AGENTS.local.md` there.
- MCP servers: `~/.cursor/mcp.json` and `.cursor/mcp.json`.
