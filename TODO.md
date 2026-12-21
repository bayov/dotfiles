# TODO

## Agents

Deferred to keep the agent setup simple (repos, git, GitHub, Datadog only).
See the vault note `agent-setup`.

- Context7: replace the always-on context7 MCP plugin (Claude and Codex) with
  the `ctx7` CLI and skill (`npx ctx7 setup`), with a free API key. Treat its
  docs as untrusted (CVE-2026-75130).
- Cloud agents: add Linear (`lq`, token as a proxy secret for
  `api.linear.app`) and LaunchDarkly (`ldcli`, read-only token).

## Second Brain

- Make sure we translate Hebrew to English for all incoming data to the second
  brain (whether from integrations or anywhere else).

## Infeasible

- Terminal support numpad keys (alt+numpad) to resize
  - Currently, this doesn't work because there's a problem with WezTerm
    establishing a better protocol with Fish shell that allows alt+numpad as
    separate keybinds to alt+arrows.
