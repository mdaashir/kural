# SESSION.md

## Current milestone
**Startup recovery for missing CUDA/model initialization failure**

## Current branch
`fix/startup-model-recovery`

## PR
To be opened after full checks and hosted CI pass.

## Scope / decisions
- Keep tray and Settings available when initial model construction fails; disable capture and model-dependent tray actions until recovery succeeds.
- Recovery dialog offers an explicit session-only CPU/int8 retry, Settings, or GPU/Doctor guidance. It does not install CUDA/cuDNN, change saved device settings, or download a model without explicit action.
- CPU retry saves no setting; users can persist CPU mode separately in Settings.
- Run-model-recovery only when runtime is active; avoid attaching a late engine after exit.
- Leave the existing failed v0.1.1 and v0.1.2 tags untouched.

## Verification so far
- Ruff check/format passed (145 files).
- Full pytest suite: 610 passed.
- Local PyInstaller bundle built; console `--version` and `--packaging-smoke` passed. Windowed executable was built but not launched.
- No real NVIDIA-library installation or GPU inference is performed by tests.

## Next steps
1. Run `ruff check .`, `ruff format --check .`, full `pytest -q`, and package smoke.
2. Review diff, commit, push, and open PR with `gh`.
3. Wait for review/merge before any separate CUDA installation wizard or installer-branding PR.

## Limitations
- GPU setup guidance is informational; it does not download or install NVIDIA libraries.
- If CPU model initialization fails, recovery remains available and no device setting is changed.
- Live GPU/microphone capture remains hardware validation work.

## Decisions recorded
- CPU fallback is explicit and session-only; user settings are not mutated.
  Reason: preserve the user's selected GPU configuration and avoid unexpected downloads/latency.
- Keep the tray alive and disable recording when no engine is ready.
  Reason: allow recovery choices without implying dictation is functional.
- `AGENTS.md` and `THIRD_PARTY_NOTICES.md` are unchanged in this code PR.
  Reason: this is an implementation change, not a provenance or policy change.

## Next-step artifacts
- This branch is the sole active recovery implementation branch.