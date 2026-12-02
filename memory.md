# Memory — History field normalization

Last updated: 2026-12-02

## Current release state
- GitHub Release `v0.1.4` and PyPI `cmd-kural==0.1.4` are published.
- GitHub Pages is deployed at `https://mdaashir.github.io/kural/`; GHCR hosts the headless API image.

## Current finding
- Valid JSONL objects with malformed field types could still crash consumers: mapping-valued `app` broke `Counter`, and list-valued `text` broke BM25 tokenization.
- Branch `fix/history-normalize-malformed-fields` normalizes known display/filter fields in returned records only; stored history is untouched.

## Verification
- Focused history test passes.
- Ruff lint/format passed (146 files); full pytest passed: 635 tests.
- Site export tests passed: 4; `git diff --check` passed.

## Next
- Complete checks, review diff, commit/push, open PR, and inspect hosted CI.
- Wait for review and merge before another task.

## Safeguards
- Preserve user history on disk and never move or republish release tags.
- Follow `AGENTS.md` branch, verification, diff-review, and PR workflow.
