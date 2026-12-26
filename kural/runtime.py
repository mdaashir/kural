# MIT License — Copyright (c) 2025 drajb & Rohit Burani
# Designed and implemented for Kural
"""Live runtime event loop and hotkey controller for Kural.

Manages recording state machine (IDLE <-> RECORDING <-> PROCESSING), global hotkey
bindings (Ctrl+Space for dictation, Ctrl+Shift+Space for commands), audio capture,
GPU inference with faster-whisper, caret insertion, and command execution.
"""

import contextlib
import logging
import sys
import threading
import time
from enum import Enum

import numpy as np

from kural.config import ConfigManager
from kural.control.executor import CommandExecutor
from kural.control.windows import insert_text_at_caret
from kural.engine.utils import beautify_hotkey, get_version

logger = logging.getLogger("kural.runtime")


class RuntimeState(Enum):
    IDLE = "idle"
    RECORDING_DICTATION = "recording_dictation"
    RECORDING_COMMAND = "recording_command"
    PROCESSING = "processing"


class KuralRuntime:
    """Central daemon coordinating global hotkeys, audio capture, transcription, and action."""

    def __init__(self, config_manager: ConfigManager | None = None):
        self.config_manager = config_manager or ConfigManager(quiet=True)
        self.state = RuntimeState.IDLE
        self._state_lock = threading.Lock()
        self._running = False

        # Load configurations
        self.whisper_cfg = self.config_manager.get_whisper_config()
        self.hotkey_cfg = self.config_manager.get_hotkey_config()
        self.vad_cfg = self.config_manager.get_vad_config()

        # Voice activity detector (lazy import)
        from kural.engine.voice_activity_detection import VadEvent, VadManager

        self._vad_event_cls = VadEvent
        self.vad_manager = VadManager(
            vad_precheck_enabled=self.vad_cfg.get("precheck_enabled", True),
            vad_realtime_enabled=self.vad_cfg.get("realtime_enabled", False),
            vad_onset_threshold=float(self.vad_cfg.get("vad_onset_threshold", 0.7)),
            vad_offset_threshold=float(self.vad_cfg.get("vad_offset_threshold", 0.55)),
            vad_min_speech_duration=float(self.vad_cfg.get("vad_min_speech_duration", 0.1)),
            vad_silence_timeout_seconds=float(
                self.vad_cfg.get("vad_silence_timeout_seconds", 20.0)
            ),
        )

        from kural.engine.model_registry import ModelRegistry

        model_registry = ModelRegistry(whisper_models_config=self.whisper_cfg.get("models", {}))

        self._model_registry = model_registry
        self.engine = None
        self._model_startup_error = ""
        self._model_lock = threading.Lock()
        self._hotkeys_registered = False
        self.recorder = None
        self.streaming = None
        self.mouse_trigger = None
        self.ducker = None
        # Gestures and Push-to-Talk tracking
        self.recording_mode = self.hotkey_cfg.get("recording_mode", "toggle")
        self.double_tap_to_lock = bool(self.hotkey_cfg.get("double_tap_to_lock", False))
        self._last_dict_press_time = 0.0
        self._hands_free_locked = False

        # Voice stop phrase matcher (Hex-inspired)
        from kural.engine.stop_phrase import StopPhraseMatcher

        sp_cfg = self.hotkey_cfg.get("stop_phrase") or {}
        self.stop_phrase_matcher = StopPhraseMatcher(
            enabled=bool(sp_cfg.get("enabled", False)),
            phrases=sp_cfg.get("phrases"),
        )
        self._stop_phrase_detected = False
        self._capture_generation = 0
        self._origin_hwnd: int | None = None

        # Recovery, adaptive learning, and app rules
        from kural.control.app_rules import AppRules
        from kural.engine.adaptive import AdaptiveLearner
        from kural.engine.recovery import LastTake, Ledger
        from kural.engine.utils import get_user_app_data_path

        recovery_cfg = self.config_manager.config.get("recovery") or {}
        max_age_s = float(recovery_cfg.get("max_age_hours", 24)) * 3600
        self.last_take = LastTake(storage_dir=get_user_app_data_path(), max_age_s=max_age_s)
        self.ledger = Ledger()
        self.app_rules = AppRules()
        self.adaptive = AdaptiveLearner()
        self.incognito = False

        # Command execution brain with ledger
        self.executor = CommandExecutor(
            ledger=self.ledger, may_retain_text=lambda: not self.incognito
        )

        # Audible feedback cues
        from kural.engine.audio_feedback import AudioFeedback

        audio_fb_cfg = self.config_manager.config.get("audio_feedback") or {}
        self.audio_feedback = AudioFeedback(
            enabled=bool(audio_fb_cfg.get("enabled", True)),
            start_sound=audio_fb_cfg.get("start_sound", ""),
            stop_sound=audio_fb_cfg.get("stop_sound", ""),
            complete_sound=audio_fb_cfg.get("complete_sound", ""),
            error_sound=audio_fb_cfg.get("error_sound", ""),
        )

        # Visual overlay (Tkinter pill) and optional system tray
        from kural.ui.overlay import LevelOverlay
        from kural.ui.tray import SystemTray

        overlay_cfg = self.config_manager.config.get("overlay") or {}
        self.overlay = LevelOverlay(
            level_provider=self._current_mic_level,
            position=overlay_cfg.get("position", "bottom-center"),
            click_through=bool(overlay_cfg.get("click_through", True)),
            enabled=bool(overlay_cfg.get("enabled", True)),
        )

        tray_cfg = self.config_manager.config.get("system_tray") or {}
        self.tray = SystemTray(
            on_toggle_dictation=self.toggle_dictation,
            on_toggle_command=self.toggle_command,
            on_paste_last=self.paste_last,
            on_retry_last=self.retry_last,
            on_toggle_incognito=self.toggle_incognito,
            is_incognito=lambda: self.incognito,
            on_open_history=self.open_history,
            on_open_cheat_sheet=self.open_cheat_sheet,
            on_open_settings=self.open_settings,
            on_exit=self.request_exit,
            enabled=bool(tray_cfg.get("enabled", True)),
            model_error=lambda: self._model_startup_error,
            on_use_cpu=self.retry_with_cpu,
            on_gpu_help=self.show_gpu_setup_guidance,
        )

        from kural.ui.fallback_window import FallbackWindow
        from kural.ui.terminal_title import TerminalTitle

        self.terminal_title = TerminalTitle()
        self.fallback_window = FallbackWindow()
        self._try_initialize_engine(self.whisper_cfg)

    def _create_engine(self, whisper_cfg: dict):
        """Build an engine for a candidate config without mutating live settings."""
        from kural.engine.whisper_engine import WhisperEngine

        return WhisperEngine(
            model_key=whisper_cfg.get("model", "large-v3-turbo"),
            device=whisper_cfg.get("device", "cuda"),
            compute_type=whisper_cfg.get("compute_type", "float16"),
            language=whisper_cfg.get("language", "en"),
            beam_size=int(whisper_cfg.get("beam_size", 5)),
            initial_prompt=whisper_cfg.get("initial_prompt", ""),
            vad_manager=self.vad_manager,
            idle_unload_minutes=int(whisper_cfg.get("idle_unload_minutes", 5)),
            languages=whisper_cfg.get("languages", ["en", "ta"]),
            indic_script=whisper_cfg.get("indic_script", "native"),
            model_registry=self._model_registry,
        )

    def _try_initialize_engine(self, whisper_cfg: dict) -> bool:
        """Build speech and capture services, retaining failure for tray recovery."""
        engine = None
        try:
            engine = self._create_engine(whisper_cfg)
            if getattr(engine, "last_error", None):
                raise RuntimeError(engine.last_error)
            self._initialize_audio_services(engine)
        except Exception as exc:
            for service in (self.streaming, self.recorder, self.mouse_trigger, self.ducker):
                cleanup = getattr(service, "stop", None) or getattr(service, "shutdown", None)
                if cleanup:
                    with contextlib.suppress(Exception):
                        cleanup()
            self.engine = None
            self.recorder = None
            self.streaming = None
            self.mouse_trigger = None
            self.ducker = None
            self._model_startup_error = str(exc)
            logger.exception("Whisper/audio initialization failed")
            if engine is not None:
                with contextlib.suppress(Exception):
                    engine._cancel_idle_timer()
            self.tray.update_menu()
            return False

        self.engine = engine
        self.whisper_cfg = dict(whisper_cfg)
        self._model_startup_error = ""
        self.tray.update_menu()
        return True

    def _initialize_audio_services(self, engine) -> None:
        """Create capture services and publish the engine only when they are ready."""
        from kural.engine.audio_ducking import AudioDucker
        from kural.engine.audio_recorder import AudioRecorder
        from kural.engine.streaming import StreamingTranscriber

        audio_cfg = self.config_manager.get_audio_config()
        duck_cfg = audio_cfg.get("ducking") or {}
        ducker = AudioDucker(
            enabled=bool(duck_cfg.get("enabled", False)),
            factor=float(duck_cfg.get("factor", 0.25)),
        )
        mouse_trigger = None
        if mouse_button := self.hotkey_cfg.get("mouse_button"):
            try:
                from kural.control.mouse import MouseButtonTrigger

                mouse_trigger = MouseButtonTrigger(
                    button=mouse_button,
                    on_press=self.toggle_dictation,
                    on_release=self.on_dictation_release,
                )
            except Exception:
                logger.exception("Could not initialize mouse button trigger")

        recorder = AudioRecorder(
            on_vad_event=self._on_vad_event,
            max_duration=int(audio_cfg.get("max_duration", 30)),
            on_max_duration_reached=self._on_max_duration,
            vad_manager=self.vad_manager,
        )
        streaming = StreamingTranscriber(
            audio_source=recorder,
            engine=engine,
            on_partial=self._on_live_partial,
        )
        self.recorder = recorder
        self.streaming = streaming
        self.mouse_trigger = mouse_trigger
        self.ducker = ducker
        self.engine = engine

    def retry_with_cpu(self) -> bool:
        """Retry failed startup on CPU for this session without changing saved settings."""
        with self._model_lock:
            if not self._running or self.engine is not None:
                return False
        candidate_cfg = self.config_manager.get_whisper_config()
        candidate_cfg.update(device="cpu", compute_type="int8")
        engine = None
        try:
            engine = self._create_engine(candidate_cfg)
            with self._model_lock:
                if not self._running or self.engine is not None:
                    return False
                self._initialize_audio_services(engine)
                self.whisper_cfg = candidate_cfg
                self._model_startup_error = ""
                self.start_hotkeys()
                self._start_mouse_trigger()
        except Exception:
            logger.exception("CPU recovery failed")
            self.overlay.flash_error("CPU startup failed — see kural.log")
            return False
        finally:
            if engine is not None and self.engine is not engine:
                engine._cancel_idle_timer()

        self.tray.update_menu()
        self.overlay.flash_success("CPU speech recognition ready for this session")
        return True

    def show_gpu_setup_guidance(self) -> None:
        """Show local GPU setup guidance without installing dependencies."""
        from tkinter import messagebox

        command = (
            "kural-console.exe --doctor" if getattr(sys, "frozen", False) else "kural --doctor"
        )
        messagebox.showinfo(
            "Kural GPU setup",
            f"Run {command} to check for missing NVIDIA CUDA 12 and cuDNN libraries. "
            "Install compatible libraries separately and restart Kural, or use CPU for this session. "
            "Kural does not install GPU libraries automatically.",
        )

    def open_history(self) -> None:
        """Launch the graphical speech & command history window."""
        from kural.ui.history_window import open_history_window

        open_history_window()

    def open_cheat_sheet(self) -> None:
        """Launch the shortcuts and commands cheat sheet reference window."""
        from kural.ui.cheat_sheet import open_cheat_sheet

        open_cheat_sheet(config_manager=self.config_manager)

    def toggle_incognito(self) -> None:
        """Toggle incognito mode: when active, zero history, learning, or audio is saved."""
        self.incognito = not self.incognito
        if self.incognito:
            if getattr(self, "last_take", None):
                self.last_take.clear()
            if getattr(self, "ledger", None):
                self.ledger.clear()
            print("🕶️  Incognito Mode ON: nothing is saved or learned")
            self.overlay.flash_success("Incognito On")
        else:
            print("🕶️  Incognito Mode OFF")
            self.overlay.flash_success("Incognito Off")

        if getattr(self, "tray", None) and hasattr(self.tray, "update_menu"):
            self.tray.update_menu()

    def paste_last(self) -> None:
        """Paste the last dictated text again from the in-memory ledger."""
        if self.incognito:
            print("⚠️  Paste Last is unavailable while Incognito Mode is active")
            self.overlay.flash_error("Incognito Mode")
            return

        text = self.ledger.last() if getattr(self, "ledger", None) else ""
        if not text:
            print("⚠️  Nothing dictated yet to paste")
            self.overlay.flash_error("Nothing dictated yet")
            return

        def _run():
            time.sleep(0.25)  # Allow tray menu to close and focus to return to target app
            insert_text_at_caret(text)
            self.overlay.flash_success("Pasted Last")

        threading.Thread(target=_run, daemon=True, name="paste-last-dictation").start()

    def retry_last(self) -> None:
        """Re-run the last spoken audio take from encrypted retention."""
        if self.engine is None:
            self._notify_model_unavailable()
            return
        if not getattr(self, "last_take", None):
            self.overlay.flash_error("No recent recording")
            return

        audio, _ = self.last_take.load()
        if audio is None or len(audio) == 0:
            print("⚠️  No recent recording available to retry")
            self.overlay.flash_error("No recent recording")
            return

        def _run():
            time.sleep(0.25)
            self.state = RuntimeState.RECORDING_DICTATION
            self._process_audio(audio)

        threading.Thread(target=_run, daemon=True, name="retry-last-take").start()

    def open_settings(self) -> None:
        """Launch the graphical settings window."""
        from kural.ui.settings_window import open_settings_window

        open_settings_window(config_manager=self.config_manager)

    def _current_mic_level(self) -> float:
        """Return the current microphone input level (0.0 - 1.0) for the overlay meter."""
        rec = getattr(self, "recorder", None)
        try:
            return float(rec.get_current_level() if rec else 0.0)
        except Exception:
            return 0.0

    def request_exit(self) -> None:
        """Request the runtime loop to stop (used by the tray Exit menu item)."""
        with self._model_lock:
            self._running = False

    def _on_vad_event(self, event) -> None:
        """Handle silence timeout from continuous VAD."""
        if getattr(event, "name", "") == "SILENCE_TIMEOUT":
            logger.info("VAD detected prolonged silence, auto-stopping recording")
            self.stop_and_process()

    def _on_max_duration(self, audio_data: np.ndarray) -> None:
        """Handle max duration reached."""
        self._process_audio(audio_data)

    def _on_live_partial(self, partial_text: str) -> None:
        """Receive live partial interim text and update the floating pill."""
        if self.state in (RuntimeState.RECORDING_DICTATION, RuntimeState.RECORDING_COMMAND):
            self.overlay.update_partial_text(partial_text)

            # Check for hands-free voice stop phrase
            matcher = getattr(self, "stop_phrase_matcher", None)
            is_hands_free = self.recording_mode == "toggle" or getattr(
                self, "_hands_free_locked", False
            )
            if (
                matcher
                and matcher.enabled
                and is_hands_free
                and self.state == RuntimeState.RECORDING_DICTATION
            ):
                matched = matcher.check_match(partial_text)
                if matched:
                    with self._state_lock:
                        if (
                            self.state != RuntimeState.RECORDING_DICTATION
                            or self._stop_phrase_detected
                        ):
                            return
                        self._stop_phrase_detected = True
                        generation = self._capture_generation
                    logger.info("Stop phrase detected; auto-stopping dictation.")
                    # Dispatched on separate thread to avoid deadlock in streaming loop.
                    threading.Thread(
                        target=self._stop_capture_if_current,
                        args=(generation,),
                        daemon=True,
                        name="stop-phrase-trigger",
                    ).start()

    def _notify_model_unavailable(self) -> None:
        """Show recovery guidance without trying to capture or transcribe audio."""
        if self._model_startup_error:
            self.overlay.flash_error("Speech recognition unavailable — open the Kural tray menu")

    def toggle_dictation(self) -> None:
        """Toggle dictation recording state on hotkey press."""
        if self.engine is None:
            self._notify_model_unavailable()
            return
        now = time.time()
        with self._state_lock:
            # Check double-tap gesture to lock hands-free
            if (
                self.double_tap_to_lock
                and (now - self._last_dict_press_time) < 0.45
                and self.state == RuntimeState.RECORDING_DICTATION
            ):
                self._hands_free_locked = True
                self._last_dict_press_time = 0.0
                print("🔒 Hands-Free Dictation Locked (speak freely, tap hotkey to stop)")
                return

            self._last_dict_press_time = now

            if self.state == RuntimeState.IDLE:
                self.state = RuntimeState.RECORDING_DICTATION
                self._capture_generation += 1
                self._stop_phrase_detected = False
                self._hands_free_locked = False
                from kural.control.windows import get_foreground_hwnd

                self._origin_hwnd = get_foreground_hwnd()
                self.recorder.start_recording()
                if getattr(self, "ducker", None):
                    self.ducker.start()
                if getattr(self, "streaming", None):
                    self.streaming.start()
                if getattr(self, "terminal_title", None):
                    self.terminal_title.update_state("recording")
                self.overlay.show_recording(is_command=False)
                self.audio_feedback.play_start()
                print("\n🎙️  Listening (Dictation Mode)...")
            elif self.state == RuntimeState.RECORDING_DICTATION:
                self._hands_free_locked = False
                self.state = RuntimeState.PROCESSING
                if getattr(self, "ducker", None):
                    self.ducker.restore()
                if getattr(self, "streaming", None):
                    self.streaming.stop()
                if getattr(self, "terminal_title", None):
                    self.terminal_title.update_state("processing")
                self.overlay.show_processing()
                self.audio_feedback.play_stop()
                threading.Thread(
                    target=self._finish_recording,
                    args=(RuntimeState.RECORDING_DICTATION,),
                    daemon=True,
                    name="finish-dictation",
                ).start()

    def on_dictation_release(self) -> None:
        """Handle key release for push-to-talk mode."""
        if self.recording_mode != "push_to_talk":
            return

        with self._state_lock:
            # If hands-free locked via double-tap, do not stop on key release
            if self._hands_free_locked:
                return

            if self.state == RuntimeState.RECORDING_DICTATION:
                self.state = RuntimeState.PROCESSING
                if getattr(self, "ducker", None):
                    self.ducker.restore()
                if getattr(self, "streaming", None):
                    self.streaming.stop()
                if getattr(self, "terminal_title", None):
                    self.terminal_title.update_state("processing")
                self.overlay.show_processing()
                self.audio_feedback.play_stop()
                threading.Thread(
                    target=self._finish_recording,
                    args=(RuntimeState.RECORDING_DICTATION,),
                    daemon=True,
                    name="finish-dictation-ptt",
                ).start()

    def toggle_command(self) -> None:
        """Toggle voice-control command recording state on hotkey press."""
        if self.engine is None:
            self._notify_model_unavailable()
            return
        with self._state_lock:
            if self.state == RuntimeState.IDLE:
                self.state = RuntimeState.RECORDING_COMMAND
                self._capture_generation += 1
                self._stop_phrase_detected = False
                self.recorder.start_recording()
                if getattr(self, "ducker", None):
                    self.ducker.start()
                if getattr(self, "terminal_title", None):
                    self.terminal_title.update_state("recording")
                self.overlay.show_recording(is_command=True)
                self.audio_feedback.play_start()
                print("\n⚡ Listening (Command Mode)...")
            elif self.state == RuntimeState.RECORDING_COMMAND:
                self.state = RuntimeState.PROCESSING
                if getattr(self, "ducker", None):
                    self.ducker.restore()
                if getattr(self, "terminal_title", None):
                    self.terminal_title.update_state("processing")
                self.overlay.show_processing()
                self.audio_feedback.play_stop()
                threading.Thread(
                    target=self._finish_recording,
                    args=(RuntimeState.RECORDING_COMMAND,),
                    daemon=True,
                    name="finish-command",
                ).start()

    def _stop_capture_if_current(self, generation: int) -> None:
        """Ignore a queued voice-stop request from a previous capture."""
        self.stop_and_process(expected_generation=generation)

    def stop_and_process(self, expected_generation: int | None = None) -> None:
        """Stop any active recording and process audio."""
        with self._state_lock:
            if expected_generation is not None and expected_generation != self._capture_generation:
                return
            if self.state in (RuntimeState.RECORDING_DICTATION, RuntimeState.RECORDING_COMMAND):
                capture_mode = self.state
                self.state = RuntimeState.PROCESSING
                if getattr(self, "ducker", None):
                    self.ducker.restore()
                if getattr(self, "streaming", None):
                    self.streaming.stop()
                if getattr(self, "terminal_title", None):
                    self.terminal_title.update_state("processing")
                threading.Thread(
                    target=self._finish_recording,
                    args=(capture_mode,),
                    daemon=True,
                    name="finish-recording",
                ).start()

    def cancel_dictation(self) -> None:
        """Abort and discard active recording without transcribing or pasting (Hex-inspired)."""
        with self._state_lock:
            if self.state not in (RuntimeState.RECORDING_DICTATION, RuntimeState.RECORDING_COMMAND):
                return

            logger.info("Cancelling recording and discarding audio buffer.")
            self.state = RuntimeState.IDLE
            self._hands_free_locked = False
            self._stop_phrase_detected = False
            self._origin_hwnd = None

            # Stop recorder and discard audio
            try:
                self.recorder.stop_recording()
            except Exception as e:
                logger.debug(f"Error stopping recorder on cancel: {e}")

            # Stop streaming interim preview
            if getattr(self, "streaming", None):
                self.streaming.stop()

            # Restore audio ducking
            if getattr(self, "ducker", None):
                self.ducker.restore()

            # Reset visual overlay
            if getattr(self, "overlay", None):
                self.overlay.hide()

            # Reset terminal title
            if getattr(self, "terminal_title", None):
                self.terminal_title.update_state("idle")

            # Audio cue for cancellation (stop sound)
            if getattr(self, "audio_feedback", None):
                self.audio_feedback.play_stop()

            print("\n🚫 Dictation cancelled (audio discarded).")

    def _finish_recording(self, capture_mode: RuntimeState) -> None:
        audio_data = self.recorder.stop_recording()
        self._process_audio(audio_data, capture_mode=capture_mode)

    def _process_audio(
        self, audio_data: np.ndarray | None, capture_mode: RuntimeState | None = None
    ) -> None:
        try:
            if audio_data is None or len(audio_data) == 0:
                print("   ✗ No audio data captured.")
                return

            if getattr(self, "last_take", None) and not self.incognito:
                self.last_take.save(audio_data)

            # Optional spectral noise suppression
            audio_cfg = self.config_manager.get_audio_config()
            ns_cfg = audio_cfg.get("noise_suppression") or {}
            if ns_cfg.get("enabled", False):
                from kural.engine.noise_suppression import apply_noise_reduction

                strength = float(ns_cfg.get("strength", 0.75))
                audio_data = apply_noise_reduction(audio_data, sample_rate=16000, strength=strength)

            mode = capture_mode or self.state
            print("⏳ Transcribing on GPU...")
            text = self.engine.transcribe_audio(audio_data)
            if not text:
                model_error = getattr(self.engine, "last_error", None)
                if model_error:
                    message = (
                        "Speech model unavailable: check CUDA/cuDNN or select CPU in Settings. "
                        "Run kural-console.exe --doctor for details; the model downloads on first use."
                    )
                    logger.error("Dictation unavailable: %s", model_error)
                    if getattr(self, "overlay", None):
                        self.overlay.flash_error(message)
                if getattr(self, "audio_feedback", None):
                    self.audio_feedback.play_error()
                return

            if mode == RuntimeState.RECORDING_COMMAND:
                print(f"👉 Command: '{text}'")
                res = self.executor.execute(text)
                status_icon = "✓" if res.success else "✗"
                print(f"   {status_icon} {res.feedback}")

                from kural.engine.history import HistoryEntry, append_history

                if not self.incognito:
                    append_history(
                        HistoryEntry(
                            text=text,
                            task="command",
                            audio_s=float(len(audio_data) / 16000.0),
                        )
                    )

                if res.action_type == "retry_take" and getattr(self, "last_take", None):
                    cached, _ = self.last_take.load()
                    if cached is not None:
                        self.state = RuntimeState.RECORDING_DICTATION
                        self._process_audio(cached)
                        return
                if res.success:
                    self.overlay.flash_success(res.feedback[:40])
                    self.audio_feedback.play_complete()
                else:
                    self.overlay.flash_error(res.feedback[:40])
                    self.audio_feedback.play_error()
            else:
                from kural.control.app_rules import apply_formatting_style
                from kural.control.windows import get_foreground_window_info
                from kural.engine.history import HistoryEntry, append_history
                from kural.engine.snippets import apply_snippets

                clip_cfg = (
                    self.config_manager.get_clipboard_config()
                    if hasattr(self.config_manager, "get_clipboard_config")
                    else {}
                )
                delivery_method = clip_cfg.get("delivery_method", "paste")
                restore_clip = bool(clip_cfg.get("restore_clipboard", True))
                return_to_app = bool(clip_cfg.get("return_to_app", True))
                origin = getattr(self, "_origin_hwnd", None)

                # Resolve the delivery window *before* selecting its formatting and
                # suppression rule. Copy-only has no window destination.
                if return_to_app and delivery_method != "copy" and origin is not None:
                    from kural.control.windows import get_foreground_hwnd, restore_foreground_window

                    if get_foreground_hwnd() != origin:
                        restore_foreground_window(origin)

                fg_info = get_foreground_window_info()
                if (
                    return_to_app
                    and delivery_method != "copy"
                    and (origin is None or fg_info is None or fg_info.hwnd != origin)
                ):
                    logger.warning(
                        "Original dictation app could not be verified; delivery withheld."
                    )
                    if getattr(self, "fallback_window", None):
                        self.fallback_window.show(
                            text,
                            reason="Could not return to the original app. Copy your dictation here.",
                        )
                    self.overlay.flash_error("App focus changed")
                    self.audio_feedback.play_error()
                    return

                # 1. Match the verified delivery app's rule
                matched_rule = (
                    self.app_rules.match_rule(
                        exe=fg_info.exe if fg_info else "",
                        title=fg_info.title if fg_info else "",
                    )
                    if fg_info
                    else None
                )

                # 2. Check if delivery is suppressed (e.g. password managers)
                if matched_rule and matched_rule.get("suppress", False):
                    print(f"🔒 Delivery suppressed by app rule ({matched_rule.get('id', 'rule')})")
                    self.overlay.flash_error("Suppressed (Password Field)")
                    self.audio_feedback.play_error()
                    return

                # 3. Apply learned corrections and Wispr Flow formatting
                if getattr(self, "adaptive", None):
                    text = self.adaptive.apply_corrections(text)

                # A partial may differ from the final transcript; only strip a
                # phrase actually present at the end of this capture's result.
                if getattr(self, "stop_phrase_matcher", None) and self._stop_phrase_detected:
                    self._stop_phrase_detected = False
                    if self.stop_phrase_matcher.check_match(text):
                        text = self.stop_phrase_matcher.strip_stop_phrase(text)
                        if not text.strip():
                            logger.info("Speech contained only the stop phrase; nothing to insert.")
                            self.overlay.flash_success("Cancelled")
                            return

                style_name = (matched_rule.get("style") if matched_rule else None) or "formal"
                is_verbatim = style_name == "verbatim"

                from kural.engine.flow_formatting import apply_flow_formatting

                text = apply_flow_formatting(text, is_verbatim=is_verbatim)
                text = apply_formatting_style(text, style_name)

                # 4. Expand inline text snippets
                snippets_cfg = self.config_manager.get_postprocess_config().get("snippets") or []
                text = apply_snippets(text, snippets_cfg)

                # 5. Caret context-aware layout planning
                if not is_verbatim:
                    from kural.control.planner import plan_insertion
                    from kural.control.windows import get_text_before_caret
                    from kural.engine.dictionary import list_hotwords

                    before_text = get_text_before_caret()
                    custom_hotwords = list_hotwords()
                    text = plan_insertion(text, before=before_text, keep_caps=custom_hotwords)

                # Focus can change again during formatting. Do not inject into a
                # different window even after the delivery rule has been selected.
                if return_to_app and delivery_method != "copy" and get_foreground_hwnd() != origin:
                    logger.warning("Original dictation window lost focus; delivery withheld.")
                    if getattr(self, "fallback_window", None):
                        self.fallback_window.show(
                            text,
                            reason="Could not return to the original app. Copy your dictation here.",
                        )
                    self.overlay.flash_error("App focus changed")
                    self.audio_feedback.play_error()
                    return

                print(f"✍️  Typed ({style_name}): '{text}'")
                inserted = insert_text_at_caret(
                    text, delivery_method=delivery_method, restore_clipboard=restore_clip
                )
                if not inserted:
                    if getattr(self, "fallback_window", None):
                        self.fallback_window.show(
                            text,
                            reason="No active text field was focused — your dictation is safe here.",
                        )
                    # Record to ledger and history so unplaced speech is preserved for Paste Last / search
                    if getattr(self, "ledger", None) and not self.incognito:
                        self.ledger.record(text)
                    if not self.incognito:
                        append_history(
                            HistoryEntry(
                                text=text,
                                task="transcribe",
                                audio_s=float(len(audio_data) / 16000.0),
                                app=fg_info.exe if fg_info else "",
                            )
                        )
                    self.overlay.flash_error("Delivery failed — saved in popup")
                    self.audio_feedback.play_error()
                    return

                # 6. Record to ledger, adaptive learner, and history.jsonl
                if getattr(self, "ledger", None) and not self.incognito:
                    self.ledger.record(text)
                if getattr(self, "adaptive", None) and not self.incognito:
                    self.adaptive.learn_text(text)

                if not self.incognito:
                    append_history(
                        HistoryEntry(
                            text=text,
                            task="transcribe",
                            audio_s=float(len(audio_data) / 16000.0),
                            app=fg_info.exe if fg_info else "",
                        )
                    )

                success_label = "Copied" if delivery_method == "copy" else "Typed"
                self.overlay.flash_success(success_label)
                self.audio_feedback.play_complete()

        finally:
            self._origin_hwnd = None
            with self._state_lock:
                self._stop_phrase_detected = False
                self.state = RuntimeState.IDLE
            if getattr(self, "terminal_title", None):
                self.terminal_title.update_state("idle")

    def start_hotkeys(self) -> bool:
        """Register global Windows hotkeys when speech recognition is available."""
        if self.engine is None:
            logger.info("Hotkeys remain disabled until speech engine recovery succeeds")
            return False
        if self._hotkeys_registered:
            return True
        try:
            import global_hotkeys

            dict_key = self.hotkey_cfg.get("recording_hotkey", "ctrl+space")
            cmd_key = self.hotkey_cfg.get("command_hotkey", "ctrl+shift+space")
            cancel_key = self.hotkey_cfg.get("cancel_hotkey", "escape")

            # Parse hotkey strings to global_hotkeys format
            def _to_bindings(hk_str: str):
                return hk_str.lower().split("+")

            # In push-to-talk mode, bind on_dictation_release to key_up event
            key_up_action = (
                self.on_dictation_release if self.recording_mode == "push_to_talk" else None
            )

            bindings = [
                [_to_bindings(dict_key), key_up_action, self.toggle_dictation],
                [_to_bindings(cmd_key), None, self.toggle_command],
            ]
            if cancel_key:
                bindings.append([_to_bindings(cancel_key), None, self.cancel_dictation])

            global_hotkeys.register_hotkeys(bindings)
            global_hotkeys.start_checking_hotkeys()
            self._hotkeys_registered = True
            logger.info("Global hotkeys registered successfully")
            return True
        except Exception as e:
            logger.warning(f"Could not bind global hotkeys: {e}")
            return False

    def _start_mouse_trigger(self) -> None:
        """Start the mouse push-to-talk hook and warn the user if it cannot."""
        if self.mouse_trigger and not self.mouse_trigger.start():
            print(
                "⚠️  Mouse push-to-talk is unavailable. Use the keyboard hotkey; "
                "details are in kural.log."
            )
            self.overlay.flash_error("Mouse button failed")

    def run(self) -> None:
        """Run the main daemon loop."""
        self._running = True
        dict_hk = beautify_hotkey(self.hotkey_cfg.get("recording_hotkey", "ctrl+space"))
        cmd_hk = beautify_hotkey(self.hotkey_cfg.get("command_hotkey", "ctrl+shift+space"))

        print("\n=======================================================")
        status = "Ready" if self.engine is not None else "Speech recognition unavailable"
        print(f"   Kural {get_version()} — {status}")
        print("=======================================================")
        print(f"   [{dict_hk}]  Dictation Mode (speech -> active cursor)")
        print(f"   [{cmd_hk}]  Command Mode (voice control)")
        print(f"   Model: {self.whisper_cfg.get('model')} ({self.whisper_cfg.get('device')})")
        print("   Press Ctrl+C to exit.\n")

        if self.engine is not None:
            self.start_hotkeys()
        if getattr(self, "terminal_title", None):
            self.terminal_title.start()
        self.overlay.start()
        self.tray.start()
        # After the overlay: it drops warnings sent before it starts.
        if self.engine is not None:
            self._start_mouse_trigger()
        try:
            if self._model_startup_error:
                self.tray.notify_model_unavailable()
            while self._running:
                if self._model_startup_error and not self.tray.is_available():
                    from kural.ui.settings_window import SettingsWindow

                    print("Tray unavailable. Update device settings, then restart Kural.")
                    SettingsWindow(config_manager=self.config_manager).show()
                    return
                time.sleep(0.1)
        except KeyboardInterrupt:
            print("\nShutting down Kural...")
        finally:
            self.shutdown()

    def shutdown(self) -> None:
        """Clean up audio streams, timers, and exit."""
        self._running = False
        for c in (
            getattr(self.ducker, "close", None),
            getattr(self.overlay, "stop", None),
            getattr(self.tray, "stop", None),
            getattr(self.mouse_trigger, "stop", None),
            getattr(self.terminal_title, "stop", None),
            getattr(self.recorder, "shutdown", None),
            getattr(self.engine, "_cancel_idle_timer", None),
        ):
            if c:
                with contextlib.suppress(Exception):
                    c()
        with contextlib.suppress(Exception):
            import global_hotkeys

            global_hotkeys.stop_checking_hotkeys()
