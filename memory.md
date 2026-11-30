# Memory — Kural Windows app branding

Last updated: 2026-12-01 03:54 IST

## Current state
- `cmd-kural==0.1.3` is published on PyPI; GitHub Release `v0.1.3` assets are checksum-verified. Do not move existing tags.
- GitHub Pages is live at `https://mdaashir.github.io/kural/`.
- The headless API image publishes to GHCR; optional Docker Hub publishing requires credentials.
- PR #106 merged: windowed `kural.exe`, console `kural-console.exe`, installer shortcuts, startup recovery entrypoints.
- PR #107 merged: tray/settings remain available after model initialization failure; explicit CPU/int8 retry is session-only; CUDA guidance is informational.
- Current branch `feat/windows-app-branding` adds `packaging/kural.ico` from the site mark and wires PyInstaller/Inno Setup to use it.

## Verification
- Last full suite before the branding changes: 610 passed.
- This branding iteration's full verification is pending.
- The Windows GUI executable is built but not launched in smoke tests to avoid model downloads and hardware interaction.

## Next
- Run Ruff/full pytest, build and smoke the Windows bundle, then review and open the branding PR.
- Wait for review/merge before starting another PR.
- Keep app icon/signing distinct: this PR adds branding but does not sign the installer.

## Retained limitations
- Windows GPU inference requires compatible external CUDA/cuDNN libraries; recovery offers guidance or an explicit CPU retry but does not install them.
- The published `cmd-kural==0.1.3` CLI/module version report is known stale; a future package release is needed for that correction.
- Real GPU, microphone, and hotkey flows need target hardware verification.
