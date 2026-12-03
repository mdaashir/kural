# Memory — Windows direct-typing newline normalization

Last updated: 2026-12-03

## Current release state
- GitHub Release `v0.1.4` and PyPI `cmd-kural==0.1.4` are published.
- GitHub Pages is deployed at `https://mdaashir.github.io/kural/`; GHCR hosts the headless API image.

## Current finding
- Direct Unicode typing treated CRLF as one Enter but emitted lone CR as Unicode scan code 13.
- Branch `fix/normalize-typed-newlines` normalizes CRLF, CR and LF to one Enter each, leaving other Unicode and paste behavior unchanged.

## Verification
- Regression covers LF, CRLF, lone CR and repeated CRLF using mocked SendInput.
- Ruff passed; full Python suite: 636 passed; site export tests: 4 passed.
- PyInstaller build and portable package smoke passed; the GUI executable was not launched.

## Next
- Finish checks and diff review, commit/push, open the focused PR, inspect hosted CI and wait for review.
- Do not start another task before the PR is reviewed and merged.

## Safeguards
- No real app text was typed; no release tags, packages or deployments were changed.
- Follow `AGENTS.md` branch, verification, diff-review, commit and PR workflow.
