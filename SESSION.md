# SESSION.md

## Current milestone
**Skip non-object rows in local JSONL history safely**

## Current branch
`fix/history-skip-non-object-records`

## PR
To be opened after final checks.

## Finding and change
- Reproduced `compute_stats()` crashing on valid JSON `null`; `search_history()` also returned scalar/list values as history entries.
- `load_history()` now skips malformed JSON and decoded non-dictionary values with warnings, preserving valid dict records and leaving the source file untouched.
- Stats, search, and the history UI share this loader, so malformed rows no longer reach consumers that expect record mappings.

## Verification
- Focused history tests: 8 passed.
- Ruff lint and format: passed (146 files).
- Full suite: 631 passed; site export tests: 4 passed.
- `git diff --check`: passed.

## Limits
- Tests use temporary JSONL data; no user history is accessed or rewritten.
- No UI redesign or destructive history cleanup is included.

## Next
- Run full checks, review the diff, commit/push, open one PR, and inspect hosted checks.
- Wait for review/merge before another task.

## Safeguards
- Do not move or publish existing release tags as part of this fix.
- Follow `AGENTS.md` branch, verification, commit, and PR workflow.
