# Memory — Kural v0.1.4 release

Last updated: 2026-12-02 02:00 IST

## Current state
- GitHub Release `v0.1.4` and PyPI `cmd-kural==0.1.4` are published. The tag points to verified `main`; all prior tags remain immutable.
- Release workflow 46723472768 passed validation, tests, Python package builds, Windows desktop installer/ZIP builds, artifact-set verification and GitHub Release publication.
- PyPI OIDC workflow 46724665056 passed after approval of the protected `pypi` environment.
- GitHub Pages is live at `https://mdaashir.github.io/kural/`; the headless API image is on GHCR. Docker Hub publishing remains optional and is not configured.

## Current documentation iteration
- Branch `docs/sync-v0.1.4-release-handoff` refreshes current release status, PyPI install guidance, and handoffs across README, CHANGELOG, RELEASE, SESSION and memory; no release action is included.
- Follow-up: the live site source `site/lib/site.ts` still targets v0.1.3 downloads; update and redeploy it in a separate PR.

## Verification
- PyPI JSON reports `cmd-kural==0.1.4`; released wheel/sdist SHA256 digests match GitHub Release metadata and `SHA256SUMS`.
- Installer, portable ZIP, wheel, sdist and checksum-manifest URLs returned HTTP 200.
- Fresh isolated `uv tool install --python 3.12 "cmd-kural[runtime,tray]==0.1.4"` reports `kural --version`, `kural.__version__`, and distribution metadata as 0.1.4.
- Main CI for current merged PRs passed (610 tests); Pages is deployed.

## Safety and release notes
- `v0.1.1` and `v0.1.2` were failed unpublished attempts; do not move or reuse their tags.
- Never move/reuse published tags. PyPI publication is manual OIDC through protected GitHub environment `pypi`; no API token.
- PyPI distribution is CLI/library-only; Windows desktop GUI is delivered by the GitHub installer/portable ZIP.
- CUDA/cuDNN are external prerequisites; the app surfaces errors and offers explicit recovery but does not install them automatically.
- No Docker Hub publication or website redesign/deployment change was performed in this release.
