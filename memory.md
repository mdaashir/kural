# Memory — GitHub Pages v0.1.4 download links

Last updated: 2026-12-02

## Current release state
- GitHub Release `v0.1.4` and PyPI `cmd-kural==0.1.4` are published; their assets and SHA256SUMS were verified.
- Pages is deployed at `https://mdaashir.github.io/kural/`; GHCR hosts the headless API image.

## This site follow-up
- The deployed Next.js downloads source had remained on v0.1.3. This branch updates shared release base, page labels/PyPI/wheel/release URLs, and a static-export regression that checks the v0.1.4 links and exact uv tool command.
- No release/tag/package changes. Pages deployment runs only after the site PR is merged to main.

## Verification
- npm ci, typecheck, lint, static export, and four site export tests passed.
- Ruff passed; pytest passed 610 tests; diff check passed.

## Next
- Finish review, commit/push/open a focused PR, and wait for merge.
- Verify live Pages links after deployment.
