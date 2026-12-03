# SESSION.md

## Current milestone
**Sync documentation after PR #123 and audit post-merge CI**

## Current branch
`docs/final-release-doc-audit`

## PR
To be opened after checks and diff review.

## Verified state
- PR #123 merged. Its first post-merge CI run failed because `test_windowed_help_is_forwarded_before_argparse_exits` counted an unrelated app-index PowerShell subprocess.
- The test was isolated on the PR branch; post-merge CI rerun **47167431898** passed. No product code changed for that CI failure.
- Current full Python suite: **636 passed**. GitHub Release `v0.1.4`, PyPI `cmd-kural==0.1.4`, and the GitHub Pages site are live.
- Docker Hub is optional and has not been configured; GHCR publishes the headless API image.

## Documentation audit
- README already points to v0.1.4 assets and shows the current 636-test badge.
- CHANGELOG incorrectly says Pages downloads still point to v0.1.3 and duplicates Unreleased sections; this PR consolidates release notes and preserves historical v0.1.0.
- No app code, release tags, packages, deployments, or user data are to be changed.

## Next
- Run Ruff and pytest, review the docs diff, commit/push and open one docs PR.
- Wait for review and merge.

## Safeguards
- Preserve `AGENTS.md` and `THIRD_PARTY_NOTICES.md`.
- Follow the branch, test, diff-review, and PR workflow in `AGENTS.md`.
