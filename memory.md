# Memory — History stats malformed-duration robustness

Last updated: 2026-12-02

## Current release state
- GitHub Release `v0.1.4` and PyPI `cmd-kural==0.1.4` are published; release assets and SHA256SUMS were verified.
- GitHub Pages is deployed at `https://mdaashir.github.io/kural/`; GHCR hosts the headless API image.
- PR #117 fixed chunk-boundary drift in live Sherpa resampling.

## Current finding
- Reproduced `compute_stats()` raising `ValueError` when JSONL history has a nonnumeric `audio_s`; `NaN` and negative durations also corrupt timing metrics.
- Branch `fix/history-stats-malformed-durations` treats malformed, non-finite, missing, and nonpositive durations as unavailable for timing aggregates while preserving text/count/date metrics and stored history.

## Verification
- History tests: 6 passed; full suite: 631 passed.
- Ruff check/format and `git diff --check` passed.
- Temporary JSONL fixtures only; no user history was accessed or modified.

## Next
- Finish review, commit, push, open one PR, and inspect hosted checks.
- Wait for user review and merge before another task.

## Safeguards
- Do not move, replace, or publish existing release tags.
- Follow `AGENTS.md` branch, checks, diff review, and PR process.
