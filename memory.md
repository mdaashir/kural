# Memory — Transcription CLI option routing

Last updated: 2026-12-02

## Current release state
- GitHub Release `v0.1.4` and PyPI `cmd-kural==0.1.4` are published; release assets and checksums were verified.
- GitHub Pages is deployed at `https://mdaashir.github.io/kural/`; GHCR hosts the headless API image.

## Current finding
- Reproduced standalone `--format` or `--output` options falling through to desktop startup unless `--transcribe` was present.
- Branch `fix/transcribe-cli-option-routing` adds those options to frozen windowed-to-console routing and returns an argparse usage error when either is used without `--transcribe AUDIO_FILE`.

## Verification
- Ruff lint/format passed; Python suite: 634 passed.
- Regression tests cover forwarded transcription arguments and orphaned format/output arguments.
- No model inference, user audio, release tag, or publication was used.

## Next
- Commit/push and open one PR; inspect hosted CI.
- Wait for review and merge before another task.

## Safeguards
- Leave existing release tags unchanged.
- Follow `AGENTS.md` branch, test, diff-review, and PR workflow.
