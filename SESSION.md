# SESSION.md

## Current milestone
**Prepare v0.1.4 to ship the Windows launcher, startup recovery, and branding**

## Current branch
`chore/cmd-kural-v0.1.4-version-fix`

## PR
Not yet opened; local changes are being verified before commit/push.

## Last completed step
PR #108 merged the windowed launcher, console CLI, and Windows branding; PR #107 merged startup recovery. A clean public PyPI install of `cmd-kural==0.1.3` reports distribution, module, and CLI versions consistently as 0.1.3.

## Current changes
- Proposed bump to `cmd-kural` 0.1.4 so a new release ships the merged desktop UX/recovery/branding work.
- `uv.lock` regenerated. No v0.1.4 tag, GitHub Release, or PyPI upload was created.

## Verification
- `uv lock --check`, locked dev resolution, wheel/sdist build, and strict Twine checks passed.
- Wheel and sdist install with `uv tool`; CLI and module report 0.1.4.
- Ruff and pytest passed (610 tests).
- Fresh PyInstaller dual-launcher bundle and extracted ZIP smoke passed; GUI was not launched.

## Next steps
1. Review the final diff and confirm the changelog, README, RELEASE, SESSION and memory describe 0.1.4 as prepared, not released.
2. Confirm the branch is clean, run final Ruff/pytest checks, then commit, push and open a preparation PR.
3. Inspect hosted CI. Wait for user review/merge; do not create the v0.1.4 tag or publish without explicit release authorization.

## Decisions
- Keep distribution name `cmd-kural`, Python import and console command `kural`; v0.1.3 remains immutable.
- Publish v0.1.4 only after its correction PR merges and the owner authorizes a new tag/release.
- PyPI OIDC uses the `pypi` environment and is approval-gated; never use an API token.

## Open prerequisites
- Before a future PyPI publish, confirm `cmd-kural` remains owned by this account, PyPI Trusted Publisher settings match `mdaashir/kural`, `publish-pypi.yml`, and `pypi`, and the protected GitHub environment plus `PUBLISH_PYPI=true` are intentionally enabled.
- Docker Hub publishing remains optional and requires Docker Hub credentials or supported OIDC configuration.
- Future separate work: marketing/docs site polish and any remaining desktop recovery UX, each on its own PR.
