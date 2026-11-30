# Memory — Startup model recovery

Last updated: 2026-11-21

## Current state
- `cmd-kural==0.1.3` is published on PyPI; GitHub Release `v0.1.3` assets are checksum-verified.
- The Next.js marketing/docs site is live on GitHub Pages at `https://mdaashir.github.io/kural/`.
- The headless API container is published through GHCR; PR #105 added repository OCI labels and optional Docker Hub support.
- PR #106 added separate windowed `kural.exe` and console `kural-console.exe` launchers and installer shortcuts.
- Current branch `fix/startup-model-recovery` keeps tray/settings available after model init errors, disables audio inputs until recovery, and offers explicit session-only CPU retry or GPU setup guidance.
- CPU retry does not mutate saved device settings. CUDA/cuDNN package installation is not automated.

## Verified
- Local Ruff check/format and full pytest suite pass (602 tests).
- Startup recovery tests mock model and audio behavior; no live NVIDIA GPU/microphone inference is exercised.
- Previous main CI and packaging jobs passed on the merged windowed-launcher PR; current recovery PR awaits final hosted checks.

## Next
- Complete package smoke, diff review, and PR creation; stop for user review/merge.
- After merge, handle branded app icon/installer artwork as a separate scoped PR.
- Keep a future CUDA setup wizard separate; require explicit consent and document exact dependencies.

## Retained limitations
- Installed Windows package does not bundle CUDA/cuDNN libraries.
- Initial Whisper model downloads occur only when engine construction is attempted; recovery choices are user-triggered.
- Setup installer is unsigned; code signing remains separate work.