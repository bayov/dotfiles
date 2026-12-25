# Backend

Applies to: `*.py`, `*.go`, `*.java`, `*.rs`, `*.sql`, and service code (APIs,
consumers, crons, workers, migrations).

Status: calibrated on 1 PR.

## Bar

- Lower bar than frontend. More comments are normal.
- Keep a narrow edge case when the failure is data loss, a security hole, a
  race, or a prod incident.
- Raise prod blast-radius questions as a short design question. One example is
  a new dependency that can block startup for every tenant.
- Raise observability gaps the PR itself creates. One example is a second stream
  in the same process whose logs can't be told apart from the first.
- Keep convention nits that the repo's own guidelines ask for (its `CLAUDE.md`,
  `AGENTS.md` or `.agents/` guides).
- Drop refactor nits that the repo's guidelines don't mention.

## Calibration log

In `20-knowledge/standards/code-review-calibration-backend.md` in the notes vault
(`~/notes` locally, or the `notes` repo next to dotfiles in cloud).
