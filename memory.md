# Memory — Final v0.1.4 documentation refresh

Last updated: 2026-12-03 23:57 IST

## Current state
- PR #123's post-merge CI failure was isolated to a windowed-help test that also invoked the app-index PowerShell subprocess; test-only correction rerun **47167431898** passed.
- Current `main` is `4fb6216`; full suite: **636 passed**.
- GitHub Release `v0.1.4`, PyPI `cmd-kural==0.1.4`, and GitHub Pages are live. GHCR hosts the headless API image; Docker Hub remains optional/unconfigured.
- Docs branch `docs/sync-current-release-docs` consolidates duplicate Unreleased changelog bullets, removes a stale Pages-download claim, and refreshes session/memory handoffs. README links were already current at v0.1.4 with a 636-test badge.

## Verification
- Ruff check and format passed; pytest: 636 passed; `git diff --check` passed.

## Next
- Commit, push and open the documentation PR; inspect hosted checks and wait for review/merge.

## Safeguards
- `AGENTS.md` and `THIRD_PARTY_NOTICES.md` are unchanged. No app code, tags, releases, packages or deployments changed.
- Follow `AGENTS.md` branch/PR workflow and wait for merge before the next task.
