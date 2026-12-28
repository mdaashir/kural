"""Tests for kural.runtime — state transitions, processing, and insertion with mocks."""

import threading
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from kural.control.windows import WindowInfo
from kural.runtime import KuralRuntime, RuntimeState


@pytest.fixture(autouse=True)
def isolated_runtime_environment(tmp_path, monkeypatch):
    """Keep real formatting rules, but never consult the user's files or desktop."""
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr(
        "kural.control.windows.get_foreground_window_info",
        lambda: WindowInfo(1001, "Test document", "winword.exe"),
    )
    monkeypatch.setattr("kural.control.windows.get_foreground_hwnd", lambda: 1001)
    # Reads real window text; test_caret.py covers it against windows the tests own.
    monkeypatch.setattr("kural.control.windows.get_text_before_caret", lambda: None)


class TestKuralRuntimeStateTransitions:
    def setup_method(self):
        self.runtime = self._build_runtime()
        # Most tests exercise dictation formatting, not a captured foreground HWND.
        self.runtime.config_manager.get_clipboard_config = MagicMock(
            return_value={"return_to_app": False}
        )

    def _build_runtime(self):
        fake_engine = MagicMock(last_error=None)
        fake_engine.model = MagicMock()
        fake_engine_cls = MagicMock(return_value=fake_engine)
        fake_vad_cls = MagicMock()
        fake_rec_cls = MagicMock()
        fake_exec_cls = MagicMock()

        with (
            patch.dict(
                "sys.modules",
                {
                    "kural.engine.voice_activity_detection": MagicMock(VadManager=fake_vad_cls),
                    "kural.engine.whisper_engine": MagicMock(WhisperEngine=fake_engine_cls),
                    "kural.engine.audio_recorder": MagicMock(AudioRecorder=fake_rec_cls),
                },
            ),
            # Replacing the module in sys.modules does not change the class the
            # runtime already imported; without this the real executor starts an
            # app-index thread that runs real PowerShell and leaks into other tests.
            patch("kural.runtime.CommandExecutor", new=fake_exec_cls),
        ):
            runtime = KuralRuntime()
        return runtime

    def test_runtime_uses_fake_executor_without_leaking_app_index_thread(self):
        assert self.runtime.executor.__class__.__module__ == "unittest.mock"
        assert not any(t.name == "app-index" for t in threading.enumerate())

    def test_shutdown_requests_audio_restoration(self):
        self.runtime.ducker = MagicMock()
        self.runtime.shutdown()
        self.runtime.ducker.close.assert_called_once()

    def test_only_internal_windowed_marker_counts_as_desktop_start(self):
        from kural.__main__ import _is_desktop_start

        assert _is_desktop_start([]) is True
        assert _is_desktop_start(["--windowed-launch"]) is True
        for argv in (
            ["--doctor"],
            ["--selftest"],
            ["--version"],
            ["--transcribe", "voice.wav"],
            ["--help"],
            ["--serve"],
            ["--future-cli-flag"],
        ):
            assert _is_desktop_start(argv) is False

    def test_windowed_launcher_routes_default_start_through_shared_parser(self):
        from unittest.mock import patch

        from kural.__main__ import windowed_main

        with (
            patch("kural.__main__.main") as main,
            patch("kural.__main__.sys.argv", ["kural.exe"]),
        ):
            windowed_main()
        main.assert_called_once_with(["--windowed-launch"])

    def test_windowed_no_arguments_reaches_runtime(self, monkeypatch):
        import sys

        from kural.__main__ import main

        runtime = MagicMock()
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        monkeypatch.setattr(sys, "executable", "C:/Kural/kural.exe")
        with (
            patch("kural.engine.log_setup.setup_logging"),
            patch(
                "kural.engine.instance_manager.acquire_single_instance_lock", return_value=(True, 1)
            ),
            patch("kural.engine.instance_manager.release_single_instance_lock"),
            patch("kural.runtime.KuralRuntime", return_value=runtime),
        ):
            main(["--windowed-launch"])
        runtime.run.assert_called_once()

    def test_windowed_transcription_options_relaunch_to_console(self, tmp_path):
        import sys

        from kural.__main__ import main

        windowed = tmp_path / "kural.exe"
        console = tmp_path / "kural-console.exe"
        windowed.touch()
        console.touch()
        with (
            patch.object(sys, "frozen", True, create=True),
            patch.object(sys, "executable", str(windowed)),
            patch("kural.__main__.subprocess.Popen") as popen,
        ):
            main(
                [
                    "--transcribe",
                    "meeting.wav",
                    "--format",
                    "json",
                    "--output",
                    "meeting.json",
                    "--windowed-launch",
                ]
            )
        popen.assert_called_once_with(
            [
                str(console),
                "--transcribe",
                "meeting.wav",
                "--format",
                "json",
                "--output",
                "meeting.json",
            ]
        )

    def test_empty_transcribe_path_returns_usage_error_without_starting_desktop(self, capsys):
        from kural.__main__ import main

        with patch("kural.runtime.KuralRuntime") as runtime:
            for path in ("", "   "):
                with pytest.raises(SystemExit) as error:
                    main(["--transcribe", path])
                assert error.value.code == 2
                assert "argument --transcribe: must not be empty" in capsys.readouterr().err

        runtime.assert_not_called()

    def test_orphaned_transcription_options_return_usage_error(self, capsys):
        from kural.__main__ import main

        for option in (("--format", "json"), ("--output", "transcript.json")):
            with pytest.raises(SystemExit) as error:
                main(list(option))
            assert error.value.code == 2
            assert "require --transcribe" in capsys.readouterr().err

    def test_dict_add_cli_reports_invalid_settings_error(self, tmp_path, monkeypatch, capsys):
        from kural.__main__ import main
        from kural.engine.dictionary import InvalidUserSettingsError

        monkeypatch.setenv("APPDATA", str(tmp_path))
        with (
            patch(
                "kural.engine.dictionary.add_hotword",
                side_effect=InvalidUserSettingsError("settings file is invalid"),
            ),
            pytest.raises(SystemExit) as error,
        ):
            main(["--dict-add", "Kural"])

        assert error.value.code == 1
        assert "settings file is invalid" in capsys.readouterr().err

    def test_windowed_doctor_relaunches_in_console_executable(self, tmp_path):
        import sys

        from kural.__main__ import main

        windowed = tmp_path / "kural.exe"
        console = tmp_path / "kural-console.exe"
        windowed.touch()
        console.touch()
        with (
            patch.object(sys, "frozen", True, create=True),
            patch.object(sys, "executable", str(windowed)),
            patch("kural.__main__.subprocess.Popen") as popen,
        ):
            main(["--doctor", "--windowed-launch"])
        popen.assert_called_once_with([str(console), "--doctor"])

    def test_windowed_launcher_redirects_streams_and_reports_startup_error(self, tmp_path):
        import os
        import sys
        from unittest.mock import patch

        from kural.__main__ import windowed_main

        fake_stdout = tmp_path / "stdout.log"
        fake_stderr = tmp_path / "stderr.log"
        original_stdout, original_stderr = sys.stdout, sys.stderr
        try:
            with (
                patch(
                    "kural.__main__.open",
                    side_effect=[fake_stdout.open("w"), fake_stderr.open("w")],
                    create=True,
                ),
                patch("os.devnull", os.devnull),
                patch("kural.__main__.sys.argv", ["kural.exe"]),
                patch("kural.__main__.main", side_effect=RuntimeError("missing CUDA DLL")),
                patch("kural.__main__._show_windowed_startup_error") as dialog,
                patch("kural.__main__.logger.exception") as log_error,
            ):
                windowed_main()
                assert "Install compatible CUDA/cuDNN" in dialog.call_args.args[0]
                assert "choose CPU mode (int8)" in dialog.call_args.args[0]
                log_error.assert_called_once_with("Kural desktop startup failed")
        finally:
            sys.stdout, sys.stderr = original_stdout, original_stderr

    def test_windowed_help_is_forwarded_before_argparse_exits(self, tmp_path):
        import sys

        from kural.__main__ import main

        windowed = tmp_path / "kural.exe"
        console = tmp_path / "kural-console.exe"
        windowed.touch()
        console.touch()
        with (
            patch.object(sys, "frozen", True, create=True),
            patch.object(sys, "executable", str(windowed)),
            patch("kural.__main__.subprocess.Popen") as popen,
            patch("kural.runtime.KuralRuntime"),
        ):
            main(["--help", "--windowed-launch"])
        popen.assert_called_once_with([str(console), "--help"])

    def test_console_launcher_preserves_cli_arguments(self):
        from unittest.mock import patch

        from kural.__main__ import console_main

        with (
            patch("kural.__main__.main") as main,
            patch("kural.__main__.sys.argv", ["kural-console.exe", "--doctor"]),
        ):
            console_main()
        main.assert_called_once_with()

    def test_packaged_launcher_dispatches_using_executable_name(self):
        import runpy
        import sys
        from pathlib import Path
        from unittest.mock import MagicMock, patch

        for exe_name, target in (
            ("kural.exe", "windowed_main"),
            ("kural-console.exe", "console_main"),
        ):
            entry = runpy.run_path(
                str(Path(__file__).parents[1] / "packaging" / "launcher_entry.py"),
                run_name="packaged_launcher_test",
            )
            chosen = MagicMock()
            other = MagicMock()
            modules = {
                "kural.__main__": MagicMock(
                    windowed_main=chosen if target == "windowed_main" else other,
                    console_main=chosen if target == "console_main" else other,
                )
            }
            with (
                patch.object(sys, "executable", f"C:/Kural/{exe_name}"),
                patch.dict(sys.modules, modules),
            ):
                entry["main"]()
            chosen.assert_called_once()
            other.assert_not_called()

    def test_pyinstaller_build_has_windowed_and_console_entrypoints(self):
        from pathlib import Path

        root = Path(__file__).parents[1]
        spec = (root / "packaging" / "kural.spec").read_text(encoding="utf-8")
        entry = (root / "packaging" / "launcher_entry.py").read_text(encoding="utf-8")
        installer = (root / "packaging" / "kural.iss").read_text(encoding="utf-8")
        icon = root / "packaging" / "kural.ico"
        assert icon.is_file()
        assert icon.read_bytes()[:4] == b"\x00\x00\x01\x00"
        assert 'name="kural-console"' in spec
        assert 'name="kural"' in spec
        assert "console=True" in spec
        assert "console=False" in spec
        assert 'icon=os.path.join(ROOT, "packaging", "kural.ico")' in spec
        assert r"SetupIconFile=..\packaging\kural.ico" in installer
        assert 'Path(sys.executable).stem.casefold() == "kural"' in entry
        assert "windowed_main()" in entry and "console_main()" in entry
        assert 'Name: "{userprograms}\\Kural"; Filename: "{app}\\kural.exe"' in installer
        assert 'Name: "{autodesktop}\\Kural"; Filename: "{app}\\kural.exe"' in installer
        assert 'Filename: "{app}\\kural-console.exe"' not in installer
        assert "Flags: checkedonce" in installer

    def test_runtime_wires_model_registry_to_engine(self):
        fake_engine_cls = MagicMock()
        fake_rec_cls = MagicMock()
        fake_vad_cls = MagicMock()
        fake_exec_cls = MagicMock()
        with (
            patch.dict(
                "sys.modules",
                {
                    "kural.engine.voice_activity_detection": MagicMock(VadManager=fake_vad_cls),
                    "kural.engine.whisper_engine": MagicMock(WhisperEngine=fake_engine_cls),
                    "kural.engine.audio_recorder": MagicMock(AudioRecorder=fake_rec_cls),
                },
            ),
            patch("kural.runtime.CommandExecutor", new=fake_exec_cls),
        ):
            runtime = KuralRuntime()
            assert runtime.executor is fake_exec_cls.return_value
            call_kwargs = fake_engine_cls.call_args.kwargs
            assert "model_registry" in call_kwargs
            assert call_kwargs["model_registry"] is not None

    def test_initial_state_idle(self):
        assert self.runtime.state == RuntimeState.IDLE

    def test_toggle_dictation_starts_recording(self):
        self.runtime.toggle_dictation()
        assert self.runtime.state == RuntimeState.RECORDING_DICTATION
        self.runtime.recorder.start_recording.assert_called_once()

    def test_toggle_command_starts_recording(self):
        self.runtime.toggle_command()
        assert self.runtime.state == RuntimeState.RECORDING_COMMAND
        self.runtime.recorder.start_recording.assert_called_once()

    def test_process_audio_dictation_types_text(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.engine.transcribe_audio.return_value = "hello world"

        with patch("kural.runtime.insert_text_at_caret", return_value=True) as mock_insert:
            fake_audio = np.zeros(16000, dtype=np.float32)
            self.runtime._process_audio(fake_audio)
            # Default style is formal (capitalized + trailing period)
            assert mock_insert.call_args[0][0] == "Hello world."
            assert self.runtime.state == RuntimeState.IDLE

    def test_process_audio_copy_only_flashes_copied(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.engine.transcribe_audio.return_value = "copy test"
        self.runtime.config_manager.get_clipboard_config = MagicMock(
            return_value={"delivery_method": "copy"}
        )
        self.runtime.overlay = MagicMock()

        with patch("kural.runtime.insert_text_at_caret", return_value=True):
            fake_audio = np.zeros(16000, dtype=np.float32)
            self.runtime._process_audio(fake_audio)
            self.runtime.overlay.flash_success.assert_called_once_with("Copied")

    def test_process_audio_returns_to_original_app_if_shifted(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.engine.transcribe_audio.return_value = "focus test"
        self.runtime._origin_hwnd = 1001
        self.runtime.config_manager.get_clipboard_config = MagicMock(
            return_value={"return_to_app": True}
        )

        with (
            patch("kural.control.windows.get_foreground_hwnd", side_effect=[2002, 1001]),
            patch(
                "kural.control.windows.get_foreground_window_info",
                return_value=WindowInfo(1001, "Document", "winword.exe"),
            ),
            patch(
                "kural.control.windows.restore_foreground_window", return_value=True
            ) as mock_restore,
            patch("kural.runtime.insert_text_at_caret", return_value=True) as mock_insert,
        ):
            self.runtime._process_audio(np.zeros(16000, dtype=np.float32))
            mock_restore.assert_called_once_with(1001)
            mock_insert.assert_called_once()

    def test_restored_password_manager_suppresses_delivery(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.engine.transcribe_audio.return_value = "secret dictation"
        self.runtime._origin_hwnd = 1001
        self.runtime.config_manager.get_clipboard_config.return_value = {"return_to_app": True}
        self.runtime.app_rules.match_rule = MagicMock(return_value={"suppress": True})

        with (
            patch("kural.control.windows.get_foreground_hwnd", return_value=2002),
            patch("kural.control.windows.restore_foreground_window", return_value=True),
            patch(
                "kural.control.windows.get_foreground_window_info",
                return_value=WindowInfo(1001, "Vault", "bitwarden.exe"),
            ),
            patch("kural.runtime.insert_text_at_caret") as insert,
        ):
            self.runtime._process_audio(np.zeros(16000, dtype=np.float32))
            self.runtime.app_rules.match_rule.assert_called_once_with(
                exe="bitwarden.exe", title="Vault"
            )
            insert.assert_not_called()

    def test_interim_password_manager_does_not_suppress_original_app(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.engine.transcribe_audio.return_value = "draft text"
        self.runtime._origin_hwnd = 1001
        self.runtime.config_manager.get_clipboard_config.return_value = {"return_to_app": True}
        restored = False

        def restore(_hwnd):
            nonlocal restored
            restored = True
            return True

        def window_info():
            if restored:
                return WindowInfo(1001, "Document", "winword.exe")
            return WindowInfo(2002, "Vault", "bitwarden.exe")

        with (
            patch("kural.control.windows.get_foreground_hwnd", side_effect=[2002, 1001]),
            patch("kural.control.windows.restore_foreground_window", side_effect=restore),
            patch("kural.control.windows.get_foreground_window_info", side_effect=window_info),
            patch("kural.runtime.insert_text_at_caret", return_value=True) as insert,
        ):
            self.runtime._process_audio(np.zeros(16000, dtype=np.float32))
            assert restored
            insert.assert_called_once()

    def test_restored_app_rule_controls_formatting_not_interim_app(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.engine.transcribe_audio.return_value = "keep raw"
        self.runtime._origin_hwnd = 1001
        self.runtime.config_manager.get_clipboard_config.return_value = {"return_to_app": True}
        self.runtime.app_rules.match_rule = MagicMock(return_value={"style": "verbatim"})

        with (
            patch("kural.control.windows.get_foreground_hwnd", side_effect=[2002, 1001]),
            patch("kural.control.windows.restore_foreground_window", return_value=True),
            patch(
                "kural.control.windows.get_foreground_window_info",
                return_value=WindowInfo(1001, "Terminal", "pwsh.exe"),
            ),
            patch("kural.runtime.insert_text_at_caret", return_value=True) as insert,
        ):
            self.runtime._process_audio(np.zeros(16000, dtype=np.float32))
            self.runtime.app_rules.match_rule.assert_called_once_with(
                exe="pwsh.exe", title="Terminal"
            )
            assert insert.call_args.args[0] == "keep raw"

    def test_focus_refusal_never_inserts_into_other_app(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.engine.transcribe_audio.return_value = "private dictation"
        self.runtime._origin_hwnd = 1001
        self.runtime.fallback_window = MagicMock()
        self.runtime.config_manager.get_clipboard_config.return_value = {"return_to_app": True}

        with (
            patch("kural.control.windows.get_foreground_hwnd", return_value=2002),
            patch(
                "kural.control.windows.get_foreground_window_info",
                return_value=WindowInfo(2002, "Notification", "teams.exe"),
            ),
            patch("kural.control.windows.restore_foreground_window", return_value=False) as restore,
            patch("kural.runtime.insert_text_at_caret") as insert,
        ):
            self.runtime._process_audio(np.zeros(16000, dtype=np.float32))
            restore.assert_called_once_with(1001)
            insert.assert_not_called()
            self.runtime.fallback_window.show.assert_called_once()
            assert self.runtime.state == RuntimeState.IDLE

    def test_claimed_restoration_without_focus_never_inserts(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.engine.transcribe_audio.return_value = "private dictation"
        self.runtime._origin_hwnd = 1001
        self.runtime.fallback_window = MagicMock()
        self.runtime.config_manager.get_clipboard_config.return_value = {"return_to_app": True}

        with (
            patch("kural.control.windows.get_foreground_hwnd", return_value=2002),
            patch(
                "kural.control.windows.get_foreground_window_info",
                return_value=WindowInfo(2002, "Notification", "teams.exe"),
            ),
            patch("kural.control.windows.restore_foreground_window", return_value=True),
            patch("kural.runtime.insert_text_at_caret") as insert,
        ):
            self.runtime._process_audio(np.zeros(16000, dtype=np.float32))
            insert.assert_not_called()
            self.runtime.fallback_window.show.assert_called_once()

    def test_focus_loss_after_rule_selection_withholds_insertion(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.engine.transcribe_audio.return_value = "private dictation"
        self.runtime._origin_hwnd = 1001
        self.runtime.fallback_window = MagicMock()
        self.runtime.config_manager.get_clipboard_config.return_value = {"return_to_app": True}
        self.runtime.app_rules.match_rule = MagicMock(return_value={"style": "formal"})

        with (
            patch("kural.control.windows.get_foreground_hwnd", return_value=2002),
            patch("kural.control.windows.restore_foreground_window", return_value=True),
            patch(
                "kural.control.windows.get_foreground_window_info",
                return_value=WindowInfo(1001, "Document", "winword.exe"),
            ),
            patch("kural.runtime.insert_text_at_caret") as insert,
        ):
            self.runtime._process_audio(np.zeros(16000, dtype=np.float32))
            self.runtime.app_rules.match_rule.assert_called_once()
            insert.assert_not_called()
            self.runtime.fallback_window.show.assert_called_once()

    def test_missing_original_window_never_inserts(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.engine.transcribe_audio.return_value = "private dictation"
        self.runtime._origin_hwnd = None
        self.runtime.fallback_window = MagicMock()
        self.runtime.config_manager.get_clipboard_config.return_value = {"return_to_app": True}

        with patch("kural.runtime.insert_text_at_caret") as insert:
            self.runtime._process_audio(np.zeros(16000, dtype=np.float32))
            insert.assert_not_called()
            self.runtime.fallback_window.show.assert_called_once()

    def test_copy_only_does_not_refocus_window(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.engine.transcribe_audio.return_value = "copy test"
        self.runtime._origin_hwnd = 1001
        self.runtime.config_manager.get_clipboard_config.return_value = {
            "delivery_method": "copy",
            "return_to_app": True,
        }
        with (
            patch("kural.control.windows.restore_foreground_window") as restore,
            patch("kural.runtime.insert_text_at_caret", return_value=True) as insert,
        ):
            self.runtime._process_audio(np.zeros(16000, dtype=np.float32))
            restore.assert_not_called()
            insert.assert_called_once()

    def test_model_initialization_error_is_reported_during_dictation(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.engine.last_error = "CUDA inference libraries are missing"
        self.runtime.engine.transcribe_audio.return_value = None
        self.runtime.overlay.flash_error = MagicMock()
        self.runtime.fallback_window.show = MagicMock()
        self.runtime.audio_feedback = MagicMock()

        self.runtime._process_audio(np.zeros(16000, dtype=np.float32))

        self.runtime.overlay.flash_error.assert_called_once_with(
            "Speech model unavailable: check CUDA/cuDNN or select CPU in Settings. "
            "Run kural-console.exe --doctor for details; the model downloads on first use."
        )
        self.runtime.fallback_window.show.assert_not_called()
        self.runtime.audio_feedback.play_error.assert_called_once()

    def test_failed_insertion_triggers_fallback_window(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.engine.transcribe_audio.return_value = "unplaced speech"
        self.runtime.fallback_window = MagicMock()
        self.runtime.overlay = MagicMock()
        self.runtime.audio_feedback = MagicMock()

        # Simulate failed insertion (e.g. no focused window / dropped keystrokes)
        with patch("kural.runtime.insert_text_at_caret", return_value=False):
            fake_audio = np.zeros(16000, dtype=np.float32)
            self.runtime._process_audio(fake_audio)
            self.runtime.fallback_window.show.assert_called_once()
            call_text = self.runtime.fallback_window.show.call_args[0][0]
            assert "Unplaced speech" in call_text
            self.runtime.overlay.flash_error.assert_called_once_with(
                "Delivery failed — saved in popup"
            )
            self.runtime.audio_feedback.play_error.assert_called_once()
            self.runtime.overlay.flash_success.assert_not_called()
            self.runtime.audio_feedback.play_complete.assert_not_called()

    def test_command_hotkey_stop_executes_instead_of_typing(self):
        self.runtime.state = RuntimeState.RECORDING_COMMAND
        self.runtime.recorder.stop_recording.return_value = np.zeros(16000, dtype=np.float32)
        self.runtime.engine.transcribe_audio.return_value = "volume up"
        result = MagicMock(success=True, feedback="Done", action_type="media")
        self.runtime.executor = MagicMock()
        self.runtime.executor.execute.return_value = result
        with (
            patch("kural.runtime.threading.Thread") as worker,
            patch("kural.runtime.insert_text_at_caret") as insert,
        ):
            self.runtime.toggle_command()
            assert self.runtime.state == RuntimeState.PROCESSING
            worker.call_args.kwargs["target"](*worker.call_args.kwargs.get("args", ()))
            self.runtime.executor.execute.assert_called_once_with("volume up")
            insert.assert_not_called()

    def test_stop_and_process_preserves_command_mode(self):
        self.runtime.state = RuntimeState.RECORDING_COMMAND
        self.runtime.recorder.stop_recording.return_value = np.zeros(16000, dtype=np.float32)
        self.runtime.engine.transcribe_audio.return_value = "volume up"
        self.runtime.executor = MagicMock()
        self.runtime.executor.execute.return_value = MagicMock(
            success=True, feedback="Done", action_type="media"
        )
        with (
            patch("kural.runtime.threading.Thread") as worker,
            patch("kural.runtime.insert_text_at_caret") as insert,
        ):
            self.runtime.stop_and_process()
            worker.call_args.kwargs["target"](*worker.call_args.kwargs["args"])
            self.runtime.executor.execute.assert_called_once_with("volume up")
            insert.assert_not_called()

    def test_process_audio_command_routes_to_executor(self):
        self.runtime.state = RuntimeState.RECORDING_COMMAND
        self.runtime.engine.transcribe_audio.return_value = "volume up"
        fake_res = MagicMock()
        fake_res.success = True
        fake_res.feedback = "Volume 70%"
        self.runtime.executor = MagicMock()
        self.runtime.executor.execute.return_value = fake_res

        fake_audio = np.zeros(16000, dtype=np.float32)
        self.runtime._process_audio(fake_audio)
        self.runtime.executor.execute.assert_called_once_with("volume up")
        assert self.runtime.state == RuntimeState.IDLE

    def test_process_empty_audio_resets_to_idle(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime._process_audio(np.array([], dtype=np.float32))
        assert self.runtime.state == RuntimeState.IDLE
        self.runtime.engine.transcribe_audio.assert_not_called()

    def test_cancel_dictation_aborts_and_discards(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.ducker = MagicMock()
        self.runtime.streaming = MagicMock()
        self.runtime.overlay = MagicMock()
        self.runtime.recorder = MagicMock()

        self.runtime.cancel_dictation()

        assert self.runtime.state == RuntimeState.IDLE
        self.runtime.recorder.stop_recording.assert_called_once()
        self.runtime.ducker.restore.assert_called_once()
        self.runtime.streaming.stop.assert_called_once()
        self.runtime.overlay.hide.assert_called_once()
        self.runtime.engine.transcribe_audio.assert_not_called()

    def test_incognito_successful_delivery_does_not_retain_transcript(self):
        from kural.engine.recovery import Ledger

        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.engine.transcribe_audio.return_value = "private dictation"
        self.runtime.ledger = Ledger()
        self.runtime.incognito = True

        with (
            patch("kural.runtime.insert_text_at_caret", return_value=True),
            patch("kural.engine.history.append_history") as save_history,
        ):
            self.runtime._process_audio(np.zeros(16000, dtype=np.float32))
            self.runtime.paste_last()

        assert self.runtime.ledger.last() == ""
        save_history.assert_not_called()

    def test_incognito_failed_delivery_does_not_retain_transcript(self):
        from kural.engine.recovery import Ledger

        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.engine.transcribe_audio.return_value = "private dictation"
        self.runtime.ledger = Ledger()
        self.runtime.incognito = True
        self.runtime.fallback_window = MagicMock()

        with (
            patch("kural.runtime.insert_text_at_caret", return_value=False),
            patch("kural.engine.history.append_history") as save_history,
        ):
            self.runtime._process_audio(np.zeros(16000, dtype=np.float32))
            self.runtime.paste_last()

        assert self.runtime.ledger.last() == ""
        self.runtime.fallback_window.show.assert_called_once()
        save_history.assert_not_called()

    def test_incognito_clears_ledger_and_disables_paste_last(self):
        from kural.engine.recovery import Ledger

        self.runtime.ledger = Ledger()
        self.runtime.ledger.record("previous text")
        self.runtime.incognito = False
        self.runtime.toggle_incognito()

        assert self.runtime.ledger.last() == ""
        with patch("kural.runtime.insert_text_at_caret") as insert:
            self.runtime.paste_last()
        insert.assert_not_called()

    def test_startup_model_failure_keeps_recovery_ui_but_skips_audio_inputs(self):
        self.runtime.engine = None
        self.runtime._model_startup_error = "CUDA DLLs missing"
        self.runtime.recorder = None
        self.runtime.streaming = None
        self.runtime.tray.notify_model_unavailable = MagicMock()
        assert self.runtime.recorder is None
        assert self.runtime.streaming is None
        self.runtime.start_hotkeys = MagicMock(return_value=False)
        self.runtime.mouse_trigger = MagicMock()
        self.runtime.overlay = MagicMock()
        self.runtime.tray = MagicMock()
        self.runtime.terminal_title = MagicMock()
        self.runtime.ducker = None
        self.runtime._running = False

        class StopAfterFirstSleep:
            @staticmethod
            def sleep(_seconds):
                raise KeyboardInterrupt

        with (
            patch("kural.runtime.time", StopAfterFirstSleep),
            patch.object(self.runtime, "shutdown") as shutdown,
        ):
            self.runtime.run()

        self.runtime.start_hotkeys.assert_not_called()
        self.runtime.mouse_trigger.start.assert_not_called()
        self.runtime.tray.start.assert_called_once()
        self.runtime.tray.notify_model_unavailable.assert_called_once()
        shutdown.assert_called_once()

    @pytest.mark.parametrize(("started", "warnings"), [(False, 1), (True, 0)])
    def test_run_warns_on_screen_when_mouse_hook_does_not_start(self, started, warnings):
        ui = MagicMock()
        ui.mouse.start.return_value = started
        self.runtime.overlay = ui.overlay
        self.runtime.mouse_trigger = ui.mouse
        self.runtime.tray = MagicMock()
        self.runtime.terminal_title = MagicMock()
        self.runtime.start_hotkeys = MagicMock(return_value=True)

        with (
            patch("kural.runtime.time.sleep", side_effect=KeyboardInterrupt),
            patch.object(self.runtime, "shutdown"),
        ):
            self.runtime.run()

        calls = [c[0] for c in ui.mock_calls]
        assert calls.count("overlay.flash_error") == warnings
        # The overlay drops messages sent before it starts.
        assert calls.index("overlay.start") < calls.index("mouse.start")

    def test_engine_init_rolls_back_partial_audio_services(self):
        self.runtime.recorder = None
        self.runtime.streaming = None
        self.runtime.mouse_trigger = None
        self.runtime.ducker = None
        engine = MagicMock(last_error=None)
        recorder = MagicMock(spec=["shutdown"])

        def fail_after_recorder(_engine):
            self.runtime.recorder = recorder
            raise RuntimeError("audio device initialization failed")

        with (
            patch.object(self.runtime, "_create_engine", return_value=engine),
            patch.object(
                self.runtime, "_initialize_audio_services", side_effect=fail_after_recorder
            ),
        ):
            assert self.runtime._try_initialize_engine(self.runtime.whisper_cfg) is False

        recorder.shutdown.assert_called_once()
        assert self.runtime.engine is None
        assert self.runtime.recorder is None
        assert "audio device initialization failed" in self.runtime._model_startup_error

    def test_missing_tray_opens_settings_for_recovery(self):
        from types import SimpleNamespace

        self.runtime.engine = None
        self.runtime._model_startup_error = "CUDA DLLs missing"
        self.runtime._running = True
        self.runtime.overlay = MagicMock()
        self.runtime.tray = MagicMock()
        self.runtime.tray.is_available.return_value = False
        settings = SimpleNamespace(show=MagicMock())
        with (
            patch("kural.ui.settings_window.SettingsWindow", return_value=settings) as window,
            patch("kural.runtime.time.sleep", side_effect=KeyboardInterrupt),
            patch.object(self.runtime, "shutdown"),
        ):
            self.runtime.run()
        window.assert_called_once_with(config_manager=self.runtime.config_manager)
        settings.show.assert_called_once()

    def test_cpu_recovery_enables_capture_for_session_without_saving(self):
        self.runtime._running = True
        self.runtime.engine = None
        self.runtime._model_startup_error = "CUDA DLLs missing"
        saved_config = self.runtime.config_manager.get_whisper_config()
        recovered = MagicMock(last_error=None)
        recorder = MagicMock()
        with (
            patch.object(self.runtime, "_create_engine", return_value=recovered) as create,
            patch.dict(
                "sys.modules",
                {"kural.engine.audio_recorder": MagicMock(AudioRecorder=recorder)},
            ),
            patch.object(self.runtime, "start_hotkeys", return_value=True) as hotkeys,
        ):
            assert self.runtime.retry_with_cpu() is True
            assert self.runtime.retry_with_cpu() is False

        create.assert_called_once_with({**saved_config, "device": "cpu", "compute_type": "int8"})
        recorder.assert_called_once()
        hotkeys.assert_called_once()
        assert self.runtime.engine is recovered
        assert self.runtime.streaming._engine is recovered
        assert self.runtime.config_manager.get_whisper_config() == saved_config
        assert not self.runtime._model_startup_error

    def test_cpu_recovery_failure_leaves_capture_disabled(self):
        self.runtime.engine = None
        self.runtime._model_startup_error = "CUDA DLLs missing"
        self.runtime.recorder = None
        self.runtime.streaming = None
        self.runtime._audio_services_ready = False
        self.runtime._running = True
        saved_config = self.runtime.config_manager.get_whisper_config()
        with (
            patch.object(
                self.runtime, "_create_engine", side_effect=RuntimeError("CPU load failed")
            ),
            patch.object(self.runtime, "start_hotkeys") as hotkeys,
        ):
            assert self.runtime.retry_with_cpu() is False

        hotkeys.assert_not_called()
        assert self.runtime.engine is None
        assert self.runtime.recorder is None
        assert self.runtime._model_startup_error
        assert self.runtime.config_manager.get_whisper_config() == saved_config

    def test_recovery_does_not_attach_engine_after_exit(self):
        self.runtime.engine = None
        self.runtime._model_startup_error = "CUDA DLLs missing"
        self.runtime._running = True
        recovered = MagicMock()

        def load(_config):
            self.runtime.request_exit()
            return recovered

        with (
            patch.object(self.runtime, "_create_engine", side_effect=load),
            patch.object(self.runtime, "_initialize_audio_services") as initialize_audio,
        ):
            assert self.runtime.retry_with_cpu() is False

        initialize_audio.assert_not_called()
        recovered._cancel_idle_timer.assert_called_once()

    def test_cancel_when_idle_is_noop(self):
        self.runtime.state = RuntimeState.IDLE
        self.runtime.recorder = MagicMock()
        self.runtime.cancel_dictation()
        self.runtime.recorder.stop_recording.assert_not_called()

    def test_repeated_stop_partials_schedule_only_one_stop(self):
        from kural.engine.stop_phrase import StopPhraseMatcher

        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.recording_mode = "toggle"
        self.runtime.stop_phrase_matcher = StopPhraseMatcher(enabled=True)
        with patch("kural.runtime.threading.Thread") as worker:
            self.runtime._on_live_partial("notes stop dictation")
            self.runtime._on_live_partial("notes stop dictation!")
            worker.assert_called_once()
            worker.return_value.start.assert_called_once()
            assert self.runtime._stop_phrase_detected is True

    def test_stop_phrase_state_cleared_on_empty_or_no_speech(self):
        self.runtime._stop_phrase_detected = True
        self.runtime.state = RuntimeState.PROCESSING
        self.runtime._process_audio(np.array([], dtype=np.float32))
        assert self.runtime._stop_phrase_detected is False

        self.runtime._stop_phrase_detected = True
        self.runtime.state = RuntimeState.PROCESSING
        self.runtime.engine.transcribe_audio.return_value = None
        self.runtime._process_audio(np.zeros(16000, dtype=np.float32))
        assert self.runtime._stop_phrase_detected is False
        self.runtime.toggle_dictation()
        assert self.runtime._stop_phrase_detected is False

    def test_cancel_clears_stop_phrase_state(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime._stop_phrase_detected = True
        self.runtime.cancel_dictation()
        assert self.runtime._stop_phrase_detected is False

    def test_detected_stop_phrase_is_stripped_from_final_transcript(self):
        from kural.engine.stop_phrase import StopPhraseMatcher

        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime._stop_phrase_detected = True
        self.runtime.stop_phrase_matcher = StopPhraseMatcher(enabled=True)
        self.runtime.engine.transcribe_audio.return_value = "I will be there. Stop dictation."
        with patch("kural.runtime.insert_text_at_caret", return_value=True) as insert:
            self.runtime._process_audio(np.zeros(16000, dtype=np.float32))
            assert insert.call_args.args[0] == "I will be there."
            assert self.runtime._stop_phrase_detected is False

    def test_partial_stop_mismatch_preserves_final_transcript(self):
        from kural.engine.stop_phrase import StopPhraseMatcher

        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime._stop_phrase_detected = True
        self.runtime.stop_phrase_matcher = StopPhraseMatcher(enabled=True)
        self.runtime.engine.transcribe_audio.return_value = "I will stop dictation tomorrow"
        with patch("kural.runtime.insert_text_at_caret", return_value=True) as insert:
            self.runtime._process_audio(np.zeros(16000, dtype=np.float32))
            assert insert.call_args.args[0] == "I will stop dictation tomorrow."
            assert self.runtime._stop_phrase_detected is False

    def test_stop_phrase_triggers_auto_stop_and_strips_phrase(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.recording_mode = "toggle"
        from kural.engine.stop_phrase import StopPhraseMatcher

        self.runtime.stop_phrase_matcher = StopPhraseMatcher(enabled=True)
        self.runtime._stop_capture_if_current = MagicMock()

        # Feed partial text ending with "stop dictation"
        self.runtime._on_live_partial("Let's wrap up this work stop dictation")

        assert self.runtime._stop_phrase_detected is True
        # Verify background stop trigger thread was scheduled
        import time

        time.sleep(0.05)
        self.runtime._stop_capture_if_current.assert_called_once_with(0)

    def test_stale_stop_request_does_not_stop_next_capture(self):
        old_generation = self.runtime._capture_generation
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.cancel_dictation()
        self.runtime.toggle_dictation()
        with patch.object(self.runtime, "_finish_recording") as finish:
            self.runtime._stop_capture_if_current(old_generation)
            assert self.runtime.state == RuntimeState.RECORDING_DICTATION
            finish.assert_not_called()

    def test_push_to_talk_release_stops_recording(self):
        self.runtime.recording_mode = "push_to_talk"
        self.runtime.state = RuntimeState.RECORDING_DICTATION

        with patch.object(self.runtime, "_finish_recording"):
            self.runtime.on_dictation_release()
            assert self.runtime.state == RuntimeState.PROCESSING

    def test_double_tap_locks_hands_free(self):
        self.runtime.double_tap_to_lock = True
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        import time

        self.runtime._last_dict_press_time = time.time()

        # Second press within 450ms
        self.runtime.toggle_dictation()
        assert self.runtime._hands_free_locked is True
        # State stays recording
        assert self.runtime.state == RuntimeState.RECORDING_DICTATION

    def test_incognito_mode_prevents_history_and_learning(self):
        self.runtime.state = RuntimeState.RECORDING_DICTATION
        self.runtime.engine.transcribe_audio.return_value = "secret dictation"
        self.runtime.last_take = MagicMock()
        self.runtime.adaptive = MagicMock()
        self.runtime.adaptive.apply_corrections.side_effect = lambda t: t

        self.runtime.toggle_incognito()
        assert self.runtime.incognito is True
        self.runtime.last_take.clear.assert_called_once()

        with (
            patch("kural.runtime.insert_text_at_caret"),
            patch("kural.engine.history.append_history") as mock_append_history,
        ):
            fake_audio = np.zeros(16000, dtype=np.float32)
            self.runtime._process_audio(fake_audio)
            # In incognito mode, history is NOT saved and adaptive learner is NOT called
            mock_append_history.assert_not_called()
            self.runtime.adaptive.learn_text.assert_not_called()
            self.runtime.last_take.save.assert_not_called()

    def test_paste_last_invokes_insert_with_ledger_text(self):
        import time

        self.runtime.ledger = MagicMock()
        self.runtime.ledger.last.return_value = "previously dictated sentence"

        with patch("kural.runtime.insert_text_at_caret") as mock_insert:
            self.runtime.paste_last()
            time.sleep(0.35)  # Wait for 0.25s thread delay
            mock_insert.assert_called_once_with("previously dictated sentence")

    def test_retry_last_reruns_cached_audio(self):
        self.runtime.last_take = MagicMock()
        fake_audio = np.zeros(16000, dtype=np.float32)
        self.runtime.last_take.load.return_value = (fake_audio, {"task": "transcribe"})

        class ImmediateThread:
            def __init__(self, target, **_kwargs):
                self.target = target

            def start(self):
                self.target()

        with (
            patch("kural.runtime.threading.Thread", ImmediateThread),
            patch.object(self.runtime, "_process_audio") as mock_proc,
        ):
            self.runtime.retry_last()
            mock_proc.assert_called_once()
            assert np.array_equal(mock_proc.call_args[0][0], fake_audio)
