# Memory — Incognito transform ledger retention

Last updated: 2026-12-02 11:05 IST

## Current release state
- GitHub Release `v0.1.4` and PyPI `cmd-kural==0.1.4` are published; release assets and SHA256SUMS were verified.
- GitHub Pages is deployed at `https://mdaashir.github.io/kural/`; GHCR hosts the headless API image.
- PR #114 updated site download links to v0.1.4; its Pages deployment succeeded.

## Current finding
- Reproduced a privacy gap: command text transforms wrote rewritten text to the recovery ledger without checking Incognito.
- Current branch `fix/incognito-transform-retention` passes a live `may_retain_text` callback into `CommandExecutor`; transform insertion remains available, but Incognito suppresses ledger recording.

## Verification
- Targeted executor tests: 14 passed; full suite: 613 passed.
- Ruff check/format and `git diff --check` passed.
- No user transcripts or persistent user files accessed; tests use fake text and an in-memory ledger.

## Next
- Review, commit, push, and open one PR; inspect its hosted privacy/security checks.
- Wait for user review and merge before another task.
