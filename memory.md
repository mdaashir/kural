# Memory — PyPI uv tool install docs

Last updated: 2026-12-01 07:36 IST

## Current state
- `cmd-kural==0.1.3` is published on PyPI. Valid install: `uv tool install --python 3.12 "cmd-kural[runtime,tray]==0.1.3"`; uv exposes the `kural` command from the distribution entry point.
- For a locally built wheel, once that wheel exists: `uv tool install --python 3.12 --from <path-to-wheel> kural`.
- PR #108 merged: branded Windows GUI executable and Inno Setup installer with multi-resolution ICO from the existing site mark.
- Current documentation branch `docs/fix-uv-tool-install-instructions` corrects README, CHANGELOG, RELEASE, SESSION and memory install/status guidance.
- The separate installed `kural.__version__`/CLI fix is still prepared for a future package release; do not move published tags.

## Verification
- Public PyPI install of `cmd-kural[runtime,tray]==0.1.3` succeeded in an isolated uv tool directory; `kural --version` printed `kural 0.1.3`.
- Site static build and export tests passed earlier in this session.
- Final Ruff/full tests pending after documentation edits.

## Next
- Run Ruff, pytest, review diff; commit and open the docs PR.
- Wait for review/merge before the next task.

## Limits
- The Python distribution does not include the Windows GUI/tray application; use the installer/portable ZIP for desktop Kural.
- Publishing future distributions requires the configured PyPI OIDC workflow and explicit environment approval.
