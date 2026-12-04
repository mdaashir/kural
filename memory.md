# Memory — Release and resampler fallback work

Last updated: 2026-12-04

## Release state
- `cmd-kural==0.1.4` is published on PyPI and GitHub Release v0.1.4.
- The GitHub Pages marketing/documentation site and GHCR headless API image are deployed.
- Published release tags are immutable; never move or reuse them.

## Current fix
- Reproduced file/API resampling failure when installed SoXR raises a runtime exception (missing-SoXR ImportError fallback already worked).
- Branch `fix/resample-runtime-fallback` adds NumPy linear interpolation fallback to both offline audio decoders.
- Focused file/API decoder tests pass; full Ruff/pytest and packaging smoke remain before PR.

## Decisions and limits
- Preserve decoding errors; only resampler exceptions use linear fallback.
- Linear interpolation is lower quality than SoXR and serves only as a compatibility fallback.
- Tests use mocked audio data; no recordings, model download, microphone, or user files were used.
- No dependency or release-tag changes in this fix.