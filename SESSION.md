# SESSION.md

## Current milestone
**Fall back safely when SoXR resampling raises an error**

## Current branch
`fix/resample-runtime-fallback`

## PR
To be opened after required checks and final diff review.

## Verified state
- Confirmed both offline decoders handled missing SoXR but failed when its resampler raised a runtime error.
- Added mocked regressions for standard 24-bit PCM WAV and soundfile decoder paths.
- Focused file/API server tests pass.
- No network, model download, or microphone was used.

## Scope and decisions
- Prefer SoXR; if it is unavailable or its resampler errors, use the existing NumPy linear interpolation fallback.
- Keep format decoding errors distinct; this fix only catches resampler failures.
- No dependency, release tag, model, deployment, or user audio changes.

## Next steps
- Run Ruff, full pytest, site tests and packaging smoke; review the diff and update docs.
- Commit, push and open a focused PR. Wait for review/merge per `AGENTS.md`.

## Limitations
- Linear interpolation is lower quality than SoXR; it is a compatibility fallback.
- No real model/GPU or live audio integration run; behavior is covered by deterministic tests.
