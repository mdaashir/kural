# Memory — Transcription JSON segment IDs

Last updated: 2026-12-04

## Release state
- `cmd-kural==0.1.4` is published on PyPI and GitHub Release v0.1.4; published tags are immutable.
- The GitHub Pages site and GHCR headless API image are deployed.

## Current fix
- Reproduced JSON segment IDs `[2, 4]` when empty Whisper segments preceded/interleaved non-empty segments.
- Branch `fix/transcription-json-contiguous-ids` filters empty segments before assigning contiguous 1-based JSON output IDs.
- Full pytest: 644 passed; site tests: 4 passed; Ruff, format and lock checks passed.

## Limits
- Text and SRT formats are unchanged. The regression uses synthetic segments, not user audio.
- No tag, release, package publish, or deployment changed.
