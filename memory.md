# Memory — Push-to-talk chord validation

Last updated: 2026-12-04 07:43 IST

## Current state
- Reproduced duplicate chord bug: `ChordMatcher("ctrl+ctrl")` activated on a single Ctrl keydown because repeated spec tokens were checked against a set of pressed keys.
- Current branch `fix/chord-reject-duplicate-keys` rejects duplicate normalized chord tokens in `parse_chord()`; distinct sided physical keys remain allowed.
- Ruff check/format pass; full suite passes 640 tests; site export tests pass 4 tests.
- No tag, release, package publish, Docker publish, or deployment changed.

## Next session
- Review and finish PR for `fix/chord-reject-duplicate-keys`; wait for user review/merge before starting another task.
- Confirm synthetic keyboard tests on the real Windows keyboard driver when available.

## Limits
- `ctrl+ctrl` is invalid; aliases such as `ctrl+control` normalize as duplicates.
- `left ctrl+ctrl` remains valid because two distinct physical keys can satisfy it.
- This parser test does not validate hardware hook behavior on every keyboard driver.
- Preserve project instructions and provenance; this Kural-native fix does not modify third-party notices.
