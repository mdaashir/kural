# Memory — Site dependency security fix

Last updated: 2026-12-02

## Current state
- Dependabot alert #1 flags critical `cross-spawn` 7.0.6 (Windows command injection) through site dev dependency `eslint -> cross-spawn`.
- Branch `fix/site-cross-spawn-security` updates only `site/package-lock.json` to patched 7.1.2; package manifest ranges are unchanged.

## Verification
- Clean npm install, `npm audit --audit-level=low`: zero vulnerabilities.
- Site typecheck, lint, static export, and four export tests pass.
- Ruff passes and pytest reports 610 passed.
- GitHub Pages is deployed at `https://mdaashir.github.io/kural/`; separately track its known v0.1.3 download links in `site/lib/site.ts`.

## Next
- Commit and open focused PR, wait for merge.
- Verify Dependabot alert #1 closes after merge to main.
