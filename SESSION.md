# SESSION.md

## Current milestone
**Route standalone transcription options correctly from the windowed launcher**

## Current branch
`fix/transcribe-cli-option-routing`

## PR
To be opened after commit and verification.

## Finding and change
- Reproduced that `--format`/`--output` without `--transcribe` could bypass the windowed-to-console handoff and fall through into desktop startup.
- File transcription arguments now trigger the frozen windowed executable to forward the complete CLI invocation to `kural-console.exe`.
- Standalone non-default `--format` or `--output` now returns an argparse usage error explaining that `--transcribe AUDIO_FILE` is required. The default `--format text` remains unchanged.
- Updated CLI help, README usage, and CHANGELOG.

## Verification
- Ruff lint/format passed (146 files).
- `pytest -q`: 634 passed.
- `git diff --check`: passed.

## Limits
- Dispatcher behavior is tested with mocked executable paths/process creation; no real audio file or model was run.
- No release tags or published packages were changed.

## Next
- Commit, push, open one PR, and inspect hosted checks.
- Wait for review/merge before another task.

## Safeguards
- Follow `AGENTS.md` branch, verification, diff-review and PR workflow.
