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

### cato-aisecurity/haka#19681 (2026-11-04)

Multi control plane config-sync client, wired into the firewall (Go, 15 files).
Drafted 3 comments. I kept 2 (both shortened) and approved.

Kept:

- Startup fails when any control plane fails its initial sync. Asked as "do we
  block startup ...", with a loose "maybe gate only on default".
- Subscriber logs don't name the control plane (metrics do).

Dropped:

- Unused passthroughs on the new multi client (`GetFeatureFlags`,
  `ForwardFeatureFlagEvents`, `Config()`). Dead code in a new file.
