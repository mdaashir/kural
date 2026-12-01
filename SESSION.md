# SESSION.md

## Current milestone
**Correct published PyPI `uv tool` install instructions**

## Current branch
`docs/fix-uv-tool-install-instructions`

## PR
To be opened after checks.

## Last completed milestone
- PR #107 merged: startup recovery keeps tray/Settings available after model initialization failure, with explicit session-only CPU retry and GPU guidance.
- PR #108 merged: native multi-resolution Kural ICO is embedded in the GUI executable and setup installer.

## Current change
- Verified a clean uv tool install from the PyPI index: `uv tool install --python 3.12 "cmd-kural[runtime,tray]==0.1.3"`; `kural --version` reports `kural 0.1.3`.
- Do not combine an index requirement `cmd-kural==...` with `--from` and a different requested tool name; the verified PyPI install command uses the distribution requirement directly. `--from` remains valid for an explicit local wheel, as documented separately.
- Updated README and release notes to separate the published PyPI install command from the optional local-wheel smoke command.

## Verification
- PyPI 0.1.3 isolated install and `kural --version`: passed.
- Site static build/export tests: passed earlier in this session.
- Ruff/full tests and diff review: pending after the final Markdown handoff update.

## Next
1. Finish memory status, run Ruff and pytest, review diff.
2. Commit, push, open docs PR with `gh`; wait for review and merge.

## Decisions
- Public PyPI installs use the matching name: `uv tool install ... "cmd-kural[...]"`.
  Reason: uv rejects `--from cmd-kural ... kural` because distribution and requested tool names differ.
- Keep a separate `--from <wheel> kural` example only for local artifact testing.

## Limitations
- `cmd-kural==0.1.3` is currently published. The prepared 0.1.4 version-reporting correction is not yet released; do not move immutable tags.
- Pages is deployed at `https://mdaashir.github.io/kural/`; Docker image is published to GHCR.
