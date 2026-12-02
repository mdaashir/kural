# Memory — History loader malformed-row robustness

Last updated: 2026-12-02

## Current release state
- GitHub Release `v0.1.4` and PyPI `cmd-kural==0.1.4` are published; release assets and checksums were verified.
- GitHub Pages is deployed at `https://mdaashir.github.io/kural/`; GHCR hosts the headless API image.

## Current finding
- Reproduced valid JSONL scalar/list records causing `compute_stats()` to raise `AttributeError` and search/UI to return invalid row types.
- Branch `fix/history-skip-non-object-records` filters the shared history loader to dict records and warns/skips malformed JSON without modifying stored files.

## Verification
- Focused history tests: 8 passed.
- Full Ruff, pytest, site tests, and packaging checks: pending final run.

## Next
- Run final checks, review diff, commit/push, open PR, and inspect hosted CI.
- Wait for review and merge before another task.

## Safeguards
- Preserve user history; malformed lines are skipped, not deleted or rewritten.
- Never move or republish existing release tags.
- Follow `AGENTS.md` branch, verification, and PR workflow.
