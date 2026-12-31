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
- Keep local computer access and saved logins off. Our dot's access to the Mac
  was on for tests and has been off since 2026-12-31, because locally we only use
  Claude. To turn it back on: the dot's profile > Customize > Devices, which also
  works on the web once the Mac was connected.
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
- The dot's profile > Customize has its Email and Calendar connections, its own
  Instructions, and Devices (seen 2026-12-30). Don't assume it reads
  `config/AGENTS.md`.
- As a secretary (dry run 2026-12-31): it read mail, calendar, Slack, Jira and
  GitHub in one go and took about 4 minutes. It says it can run a scheduled
  brief, deliver it here or as a Slack DM, watch for new messages, draft mail and
  create events. Those are its own claims, not tested. By default it asks before
  it sends mail or contacts others, but creates private calendar events right
  away. So its Instructions only add a rule for calendar changes. Don't repeat
  what it already does by default.
- Schedules: ask for one in its chat. It then shows under its profile >
  Activity (2026-12-31).
- Model: the docs name GPT-6.1 Terra. Effort isn't settable in the docs.
- No zero data retention for dots or for tasks with local computer access.

### Reaching Claude Code from a dot or Codex

**We don't do this (decided 2026-12-31).** Dot and Codex stay separate from
Claude. Coding goes to Claude: they give the user a prompt to copy (see "Coding
goes to Claude" in `config/AGENTS.md`, and the dot's own Instructions). The rest
of this section is what we tried, in case we want it later.

- The dot can't use claude.ai in its own browser: a Cloudflare "Verify you are
  human" check comes before the login page. It's there to keep bots out, so
  don't pass it for the dot.
- No outside tool can read a Claude cloud session. A trigger only starts one,
  and `claude -p --cloud <id>` only sends a message.

There's no built-in link. We run the `claude` CLI on the Mac and start sessions
there, not in Claude cloud (decided 2026-12-30). A script can start and message
cloud sessions, but can't list, read or archive them (see
[cloud.md](cloud.md)).

From a dot this needs local computer access: its profile > Customize > Devices
in the ChatGPT desktop app on that computer. The web page only lists the dot's
own computer until then. Tested 2026-12-30:

- A dot runs shell commands on the Mac directly. `cc-session list` worked.
- `cc-session start` failed with EPERM on a `mkdir` in the home folder, because
  the dot's shell is sandboxed.
- Through a Codex task it fails the same way (2026-12-31). A "local" task that a
  dot starts runs in ChatGPT's cloud and attaches to the Mac ("Environment
  Management"). It leaves no session file in `~/.codex/sessions` and ran at
  medium effort, not our default. So it doesn't seem to read our
  `~/.codex/config.toml` or rules, and the `cc-session` rule didn't apply.
- The task was in "Ask for approval" mode, but was told to stop on a block.
  Letting it ask the user to approve the command is untested.
- The dot first refused the Codex route as a way around the block. It agreed
  after the user explained that the route is separate and approved.
- The dot has no sandbox or approval setting per computer, only on, off and
  delete. Don't make `~/.claude` writable for sandboxed agents to fix this: it
  holds Claude's settings and hooks, which run outside the sandbox.

- The dot also has its own cloud computer, which works with the Mac off. It can
  reach `api.anthropic.com` (tested 2026-12-31 without a token, got a 404). So it
  could start a Claude cloud task through the task's API trigger. Not built yet.
- The API trigger ([docs](https://code.claude.com/docs/en/routines.md), read
  2026-12-31, research preview): `POST .../routines/<id>/fire` with a token and
  the task as `text`. It returns the session's URL. The token can only start that
  one task, not read results or send messages. The saved prompt must say to act
  on the text, because Claude gets it marked as untrusted. Runs use the owner's
  account and usage, and get all their connectors unless some are removed.
- A dot has no env vars or secrets of its own (checked its profile and the docs,
  2026-12-31). Customize > Passwords is only for website logins. Codex cloud
  environments do have HTTP secrets, so keep the token there and let the dot
  start a Codex cloud task that calls the trigger. A task that a dot starts
  does get the environment's HTTP secrets (tested on `haka` 2026-12-31).
- Another route is tagging `@Claude` in Slack. A Claude organization owner has to
  turn it on per channel. Untested from a dot.

Use `cc-session` (`pybayov/src/pybayov/cato/cc_session.py`), not `claude`:

- `start <name> --repo haka --tier light "<task>"` prints the session's id.
  haka gets a `ws` pool clone, `notes` and `dotfiles` run in place. The tier
  (search, light, default, hard) picks the model and effort.
- `list`, `read <id>`, `send <id> "<message>"`, `stop <id>`, `remove <id>`.
- `send`, `stop` and `remove` only work on sessions it started.
- Sessions run in auto mode. One that waits for a permission shows up as
  `blocked`, and only the user answers it (`claude attach <id>`).

Codex runs it outside its sandbox through
[a rule](../../../.codex/rules/cc-session.rules), because the sandbox blocks
writes to `~/.claude`. The full cycle passed from a shell and from `codex exec`
on 2026-12-30. Don't assume a dot reads those local rules.

What we learned about `claude --bg` that day:

- `claude stop` returns before the process is gone. A `--bg --resume` right
  after it copies the session under a new id. `cc-session` waits.
- `claude logs` prints the raw terminal screen. The answers are in
  `~/.claude/projects/*/<sessionId>.jsonl`.
- In an untrusted clone it fails (see [local.md](local.md)).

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
