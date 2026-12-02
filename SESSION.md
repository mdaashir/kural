# SESSION.md

## Current milestone
**Preserve live streaming resampler state across microphone callbacks**

## Current branch
`fix/streaming-resampler-state`

## PR
To be opened after final review and checks.

## Finding and change
- Reproduced callback-boundary drift in Sherpa live preview: independently resampling 48 kHz chunks of 1 sample yielded zero output samples, while 2-sample chunks yielded 24,000 instead of the expected 16,000.
- Replaced per-callback soxr resampling with a stateful `ResampleStream` per continuous recognition segment.
- Flush filter-delayed samples before Sherpa endpoint finalization and recording-stop finalization; reset/recreate filter state on recognizer reset or sample-rate change.
- Whole-buffer final Whisper audio path is unchanged.

## Verification
- Focused streaming recognizer/delivery tests: 27 passed.
- `ruff check .`, `ruff format --check .`: passed (145 files).
- `pytest -q`: 629 passed.
- `git diff --check`: passed.

## Limits
- Resampling is validated against local soxr whole-buffer output at 48 kHz and 44.1 kHz using uneven synthetic chunks.
- Live microphone, Sherpa model, GPU and overlay timing were not exercised.

## Next
- Complete diff review, commit, push and open one PR; inspect hosted checks.
- Wait for review/merge before another change.

## Safeguards
- Do not alter existing release tags or publish a release as part of this fix.
- Follow `AGENTS.md` branch, test, review and PR process.
