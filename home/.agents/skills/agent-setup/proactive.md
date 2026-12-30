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

### Reaching Claude Code from a dot or Codex

There's no built-in link. We run the `claude` CLI on the Mac and start sessions
there, not in Claude cloud (decided 2026-12-30). A script can start and message
cloud sessions, but can't list, read or archive them (see
[cloud.md](cloud.md)). From a dot this needs local computer access, and is
untested.

Tested from a plain shell on 2026-12-30:

- Start: `claude --bg --name <name> --model <model> "<task>"` in a trusted
  clone. It prints a short id. In an untrusted one it fails (see
  [local.md](local.md)).
- List: `claude agents --json` (id, sessionId, cwd, name, status, state). Add
  `--all` for finished background ones.
- Read: `claude logs <id>` prints the raw terminal screen, which is hard to
  parse. The transcript is cleaner:
  `~/.claude/projects/<cwd with dashes>/<sessionId>.jsonl`.
- Follow up: `claude stop <id>`, then `claude --bg --resume <full sessionId>
  "<message>"`. Without the stop, a session that's still open is copied under a
  new id, even when it's idle.
- Clean up: `claude stop <id>`, then `claude rm <id>`. The transcript stays.

From Codex (`codex exec`, workspace-write sandbox, 2026-12-30): listing works.
Starting fails with `EPERM` on `mkdir ~/.claude/jobs/<id>`, so it has to run
outside the sandbox. [Codex rules](https://learn.chatgpt.com/codex/rules.md)
can allow a command prefix. Don't assume a dot reads those local rules.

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
