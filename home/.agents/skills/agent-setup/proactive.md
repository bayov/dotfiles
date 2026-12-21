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
