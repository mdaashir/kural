# Memory — Inline snippet punctuation

Last updated: 2026-12-04 08:54 IST

## Current state
- Reproduced inline snippet expansion dropping trailing `.`, `,`, `!`, and `?` because the regex match included the punctuation but the replacement discarded it.
- Branch `fix/snippet-preserve-punctuation` preserves punctuation after the replacement; standalone snippets and expansion text are unchanged.
- Ruff passes; full suite: 641 passed; site export tests: 4 passed.

## Next session
- Finish diff review, commit, push, and open one focused PR. Wait for user merge before any next task.

## Limits
- Tests cover pure text transformation only. No live microphone, GPU, or Windows UI was run.
- Hosted CI has not run yet for this branch.
- No tags/releases, packages, or deployments were modified.
