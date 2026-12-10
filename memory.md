# Memory — Dictionary settings preservation

Last updated: 2026-12-04

## Release state
- `cmd-kural==0.1.4` is published on PyPI and GitHub Release v0.1.4; published tags are immutable.
- The GitHub Pages site and GHCR headless API image are deployed.

## Current fix
- Reproduced `add_hotword()` replacing malformed `user_settings.yaml` with a hotword-only mapping.
- Branch `fix/dictionary-preserve-malformed-settings` makes dictionary add fail closed with `InvalidUserSettingsError` and preserves the original file bytes.
- CLI reports the invalid-settings condition distinctly from duplicate/empty words.
- Tests use temporary files; no real user configuration was read or changed.
- Ruff, full pytest, and site tests remain to be run for this iteration.

## Limits
- The fix does not repair malformed settings; it reports the parse issue and preserves the file for manual recovery.
- No release tag, package publication, or deployment is part of this change.
