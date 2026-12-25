# Frontend

Applies to: `*.ts`, `*.tsx`, `*.js`, `*.jsx`, `*.css`, `*.scss`, and anything
under a web app or frontend package (`web/`, `services/frontend/`).

Status: calibrated on 1 PR.

## Bar

- High bar. A handful of comments even on a 30-file PR.
- Raise what the user sees: wrong or awkward text, the same text shown twice, a
  wrong plural, two words for the same action, a control disabled or enabled at
  the wrong time.
- Drop refactor nits with no behavior change: a redundant field, re-export
  shims, import paths, file layout.
- Drop UI edge cases that need several unlikely steps in a row.
- Drop asks to change a flow the author designed, like adding a confirm dialog.

## Calibration log

In `20-knowledge/standards/code-review-calibration-frontend.md` in the notes vault
(`~/notes` locally, or the `notes` repo next to dotfiles in cloud).
