# Memory — cmd-kural 0.1.4 release preparation

Last updated: 2026-12-01

## Current state
- `cmd-kural==0.1.3` is published; a clean public uv-tool install reports `kural.__version__` and `kural --version` as 0.1.3.
- PRs #107 and #108 merged startup recovery, separate windowed/console launchers, shortcuts, and Windows icon branding.
- Current branch `chore/cmd-kural-v0.1.4-version-fix` bumps version/lock/docs to 0.1.4 so the next package release contains those merged changes. No tag or publication has occurred.

## Verification
- `uv lock --check`; locked development dependency resolution; wheel/sdist builds; strict Twine checks: passed.
- Both local package artifacts install with `uv tool`; CLI/module version checks report 0.1.4.
- Ruff passes; pytest: 610 passed.
- Windows dual-launcher PyInstaller build and extracted-archive smoke pass; GUI is deliberately not launched.

## Next
- Current 0.1.4 changes are a release-preparation draft, not a published release; the public README/download links remain on v0.1.3.
- Review, commit, push and open one preparation PR; wait for user review/merge, then verify hosted CI.
- Create/push `v0.1.4` only after merge and explicit user release authorization; then verify GitHub assets and checksums.

## Safety limits
- Never move or reuse immutable tags `v0.1.1`, `v0.1.2`, or `v0.1.3`.
- PyPI publication remains OIDC-gated by `PUBLISH_PYPI=true` and the protected `pypi` environment; no API token.
- No PyPI publish, GitHub release, GHCR update, or Pages deployment occurred in this preparation.
- `AGENTS.md` is authoritative for branch, PR, and release workflow.
