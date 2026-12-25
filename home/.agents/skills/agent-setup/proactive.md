# Proactive agents

Read 2026-12-21.

## OpenAI dots

Docs: [dots](https://learn.chatgpt.com/codex/dots),
[getting started](https://learn.chatgpt.com/codex/dots/getting-started),
[security](https://learn.chatgpt.com/codex/enterprise/dots-security).

- An always-on ChatGPT agent. It runs Codex tasks and reports back.
- On by default for Enterprise since 2026-11-18.
- Triggers: schedules, events you define, and its own follow-ups. Connecting
  Slack alone watches nothing.
- Its tasks count toward Codex limits.
- Setup: create a dot in the ChatGPT desktop app, connect GitHub, point it at a
  Codex cloud environment, add schedules (for example a morning PR check).
- Keep local computer access and saved logins off until the security page is
  read.
- Local computer access (read 2026-12-27,
  [computers and apps](https://learn.chatgpt.com/codex/dots/computers-and-apps)):
  opt-in per computer from the dot profile. The computer must stay online with
  the ChatGPT app open. The docs say it can manage local Codex tasks. They
  don't say whether it gets a plain shell.
- It can start ChatGPT and Codex threads and follow up on threads it started.
  The docs don't mention other vendors' agents, custom MCP servers, or a
  webhook or API to trigger it.
- Uses account plugins (GitHub, Gmail, Drive) and Slack as a channel. Local
  skills need a connected computer.
- Model: the docs name GPT-6.1 Terra. Effort isn't settable in the docs.
- No zero data retention for dots or for tasks with local computer access.

### Reaching Claude Code from a dot

There's no built-in link. The only path is local computer access running the
`claude` CLI on that computer (untested, 2026-12-27):

- `claude agents --json`: active local sessions, interactive and background,
  with id, cwd, name and state. Add `--all` for finished background ones.
- `claude logs <id>`: a background session's recent output.
- `claude --bg "<task>"`: start a background session. `claude --bg --resume
  <id> "<message>"` continues one.
- `claude --cloud "<task>"` (with `--environment <id>`): start a cloud session.
  Listing cloud sessions from the CLI is **unverified**.

## Claude Duet

Docs: [get started](https://support.claude.com/en/articles/17631495-get-started-with-claude-duet),
[security](https://claude.com/resources/articles/claude-duet-safety-privacy-and-security).

- An always-on Claude agent, used from the Claude apps.
- Enterprise: private beta, by request. Org owners turn it on.
- Triggers: chat, tasks, schedules, and checking connected apps every few
  hours. No events.
- Uses account connectors, plugins and skills. It can message Claude Code
  sessions after asking. Repo access is **unverified**.
- Uses plan usage, from the weekly limit.
- It doesn't always ask before running scheduled tasks.
