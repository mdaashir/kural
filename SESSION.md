# SESSION.md

## Current milestone
**Prevent voice transforms from retaining text in Incognito**

## Current branch
`fix/incognito-transform-retention`

## PR
To be opened after final review.

## Finding and change
- Confirmed a real Incognito privacy gap: “wrap that in quotes” and similar voice transforms record rewritten selected/last-take text in `CommandExecutor`'s ledger without checking Incognito.
- Added a live `may_retain_text` callback to `CommandExecutor`. Runtime wires it to the current Incognito state; transformed output is still inserted but is not recorded while Incognito is active.
- Normal mode and other executor callers retain existing behavior.

## Verification
- Targeted executor tests: 14 passed.
- Ruff check and format passed (145 files).
- Full Python suite: 613 passed.
- `git diff --check`: passed.

## Next
1. Review/commit/push this focused change and open one PR.
2. Wait for review and merge before another task.
3. Check that the relevant privacy/security CI passes.

## Limits
- The regression uses fake selected text and an in-memory ledger; no user content is accessed.
- No network access, external services, GPU, or microphone used.
