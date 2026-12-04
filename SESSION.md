# SESSION.md

## Current milestone
**Reject duplicate keys in push-to-talk chords**

## Current branch
`fix/chord-reject-duplicate-keys`

## PR
To be opened after final diff review and commit.

## Verified state
- PR #126 merged; local `main` was synced before this fix.
- Reproduced `ChordMatcher("ctrl+ctrl")` activating after one Ctrl keydown.
- `parse_chord()` now rejects duplicate normalized tokens; ordinary valid chords retain existing behavior.
- Ruff passes and the full test suite passes (**640 tests**).
- Site export tests pass (**4 tests**).

## Next step
Review the focused diff, commit and push this branch, open a PR, then wait for review/merge per `AGENTS.md`.

## Scope and decisions
- Duplicate aliases are rejected after canonical normalization (for example `ctrl+control`).
- Distinct physical modifiers remain valid (for example `left ctrl+ctrl` can require both Ctrl keys).
- Invalid specs fail closed as an empty chord; no destructive operations or user config were changed.

## Verify / limitations
- Listener behavior is covered with synthetic key events; physical keyboard-driver behavior still needs target-machine verification.
- No release tag, published package, or deployment was changed by this PR.

## Decisions
- Validate safety at chord parsing, the common consumer boundary, rather than adding separate settings-only validation.
  Reason: all chord consumers then fail closed consistently.
- Keep LICENSE, THIRD_PARTY_NOTICES and AGENTS.md unchanged; no third-party files were ported.
  Reason: this is a small Kural-native validation fix.
- Follow the `AGENTS.md` branch, test, diff-review, commit and PR workflow.
