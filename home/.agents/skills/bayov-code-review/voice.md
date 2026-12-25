# Review comment voice

The global AGENTS.md rules ("Write in my voice", no em dash, no semicolon) still
apply. These rules are for PR comments in particular.

## Rules

- Lead with the point. A clear fix starts with the imperative ("Use `isLoading`
  here instead"). When you're unsure what the author meant, ask a direct
  question ("Is this supposed to be renamed?").
- Give the reason in one short clause, often in parentheses. No paragraph of
  evidence.
- Show what the user would see. Quote the wrong text and the right text. Render
  UI as a markdown quote block.
- Don't explain what the author can check: generated type names, backend status
  codes, other threads, bot comments, line numbers elsewhere.
- Leave room for a reason you can't see ("unless we have real different
  actions?").
- Casual is fine: "A bit awkward no?", "probably".
- Use "we" for the team and the product ("Do we use Mark or Flag?").
- Mention sibling code in a few words ("X does the same.").
- No "Nit:" prefix, no severity tags, no "Can we ...?" softeners, no list of
  every place it happens.
- One to three sentences. A quote block plus a line or two at most.
- When the ask is clear, the ask is the whole comment ("Make sure we also ...").
  Leave out the example and the how-to. The author knows how to add a field to
  a logger.
- For a design question, ask it and then offer the fix loosely ("Maybe we ...").
  Don't list the consequences (rollout, scale-up, restarts). The question
  already implies them.

## Before and after

Real pairs (my draft, then what I posted) are in
`20-knowledge/standards/code-review-voice-examples.md` in the notes vault
(`~/notes` locally, or the `notes` repo next to dotfiles in cloud). Read them when the vault is there. They quote internal PRs,
so they stay out of this public repo.
