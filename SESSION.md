# SESSION.md

## Current milestone
**Update GitHub Pages download links to Kural v0.1.4**

## Current branch
`feat/nextjs-pages-site` (confirm the actual branch before commit)

## PR
To be opened after final verification.

## Change
- Updated the site release base and downloads page from v0.1.3 to published v0.1.4: Windows setup/portable ZIP, PyPI project, wheel, and release notes.
- Updated homepage release label and added export assertions that pin the displayed version, download links, and valid `uv tool install` command.

## Verification
- Site `npm ci`, typecheck, lint, static build/export, and 4 export tests: passed.
- Python Ruff checks and full suite: passed (610 tests).
- `git diff --check`: passed.
- Live Pages source had stale v0.1.3 links; this PR updates source and validates generated export locally. Deployment is only after merge.

## Next
- Inspect actual branch, commit, push, open focused PR, and wait for review/merge.
- After deployment, confirm Pages download links point to v0.1.4.

## Safeguards
- Do not create or move release tags or republish packages for this site-only fix.
- Preserve GitHub Pages project base path `/kural/`.
