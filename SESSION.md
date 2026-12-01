# SESSION.md

## Current milestone
**Refresh v0.1.4 release, PyPI install, and deployment handoffs**

## Current branch
`docs/sync-v0.1.4-release-handoff`

## PR
To be opened after checks.

## Verified release state
- PR #110 merged; `main` is at `9a6cd063`. GitHub Release `v0.1.4` and PyPI `cmd-kural==0.1.4` are published.
- Release workflow 46723472768 and PyPI OIDC workflow 46724665056 succeeded.
- Release assets/checksums and PyPI wheel/sdist hashes verified. Fresh uv-tool install reports distribution, module, and CLI versions as 0.1.4.
- GitHub Pages deployment exists; homepage/docs endpoints returned HTTP 200.

## This documentation iteration
- README latest-release/download links and package examples refer to v0.1.4.
- Release guide records the successful v0.1.4 GitHub/PyPI publication; v0.1.3 upload details remain historical.
- Known follow-up: `site/lib/site.ts` still links v0.1.3 downloads; update and deploy it in a separate Pages PR.
- No package, workflow, tag, or deployment changes are part of this docs-only PR.

## Verification
- Ruff lint/format pass (145 files); `pytest -q`: 610 passed.
- `git diff --check` passes.
- Release asset checksums and PyPI install were verified during the v0.1.4 release; no new upload was triggered here.

## Next steps
1. Commit, push, and open a focused documentation PR; wait for review/merge.
2. Then update the Pages source/download links in a separate PR.

## Release safeguards
- Do not move or reuse immutable release tags.
- PyPI publishing is manual OIDC through the protected `pypi` environment; no API token is used.
