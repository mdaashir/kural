# SESSION.md

## Current milestone
**Preserve punctuation after inline spoken-snippet expansion**

## Current branch
`fix/snippet-preserve-punctuation`

## PR
To be opened after final checks and diff review.

## Verified state
- Reproduced: `"Please ping me."` expanded to `"Please message sent"`, dropping the period.
- The snippet regex matched trailing punctuation, but replacement discarded it.
- Regression covers trailing `.`, `,`, `!`, and `?`.
- Ruff passed; full suite: 641 passed; site export tests: 4 passed.
- Local `main` remains unchanged and in sync with `origin/main`.

## Scope
- Preserve matched trailing punctuation after anywhere-mode snippet replacement.
- Leave trigger matching, standalone (`alone`) mode, and expansion text unchanged.
- No release, runtime dependency, or deployment changes.

## Next
- Repeat required checks, review diff, commit and open the focused PR.
- Wait for review and merge before starting another task, per `AGENTS.md`.

## Limitations
- Tests exercise the pure formatter; no microphone, GPU, or desktop UI was used.
- GitHub-hosted checks have not yet run for this branch.

## Decisions
- Keep punctuation outside the trigger replacement payload and append it unchanged.
  Reason: formatting commands must not silently erase the sentence boundary punctuation the user spoke.
- Preserve project attribution and instructions; no third-party code was changed.
  Reason: this is a Kural-native formatting fix.