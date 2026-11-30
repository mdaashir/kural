"""Tests for kural.ui.tray — graceful degradation when pystray is unavailable."""

from unittest.mock import MagicMock, patch

from kural.ui.tray import SystemTray


class TestSystemTrayAvailability:
    def test_disabled_tray_is_unavailable(self):
        tray = SystemTray(enabled=False)
        assert tray.is_available() is False

    def test_start_without_pystray_is_noop(self):
        tray = SystemTray(enabled=True)
        if not tray.is_available():
            tray.start()  # must not raise
            tray.stop()  # must not raise

    def test_availability_matches_pystray_presence(self):
        tray = SystemTray(enabled=True)
        expected = True
        try:
            import pystray  # noqa
        except ImportError:
            expected = False
        assert tray.is_available() is expected


class TestSystemTrayCallbacks:
    def test_callbacks_are_stored(self):
        on_dict = MagicMock()
        on_cmd = MagicMock()
        on_paste = MagicMock()
        on_retry = MagicMock()
        on_incog = MagicMock()
        on_hist = MagicMock()
        on_cheat = MagicMock()
        on_settings = MagicMock()
        on_exit = MagicMock()
        tray = SystemTray(
            on_toggle_dictation=on_dict,
            on_toggle_command=on_cmd,
            on_paste_last=on_paste,
            on_retry_last=on_retry,
            on_toggle_incognito=on_incog,
            is_incognito=lambda: True,
            on_open_history=on_hist,
            on_open_cheat_sheet=on_cheat,
            on_open_settings=on_settings,
            on_exit=on_exit,
        )
        assert tray.on_toggle_dictation is on_dict
        assert tray.on_toggle_command is on_cmd
        assert tray.on_paste_last is on_paste
        assert tray.on_retry_last is on_retry
        assert tray.on_toggle_incognito is on_incog
        assert tray.is_incognito() is True
        assert tray.on_open_history is on_hist
        assert tray.on_open_cheat_sheet is on_cheat
        assert tray.on_open_settings is on_settings
        assert tray.on_exit is on_exit

    def test_cpu_retry_requires_confirmation(self):
        retry = MagicMock(return_value=True)
        tray = SystemTray(enabled=False, on_use_cpu=retry)
        with (
            patch("tkinter.messagebox.askyesno", side_effect=[False, True]) as confirm,
            patch("tkinter.messagebox.showerror") as show_error,
        ):
            tray._confirm_cpu_retry()
            retry.assert_not_called()
            tray._confirm_cpu_retry()
        show_error.assert_not_called()
        retry.assert_called_once_with()
        assert "may download" in confirm.call_args.args[1]

    def test_cpu_retry_decline_never_calls_engine(self):
        retry = MagicMock()
        tray = SystemTray(enabled=False, on_use_cpu=retry)
        with patch("tkinter.messagebox.askyesno", return_value=False):
            tray._confirm_cpu_retry()
        retry.assert_not_called()

    def test_recovery_callbacks_start_cpu_retry_and_gpu_guidance(self):
        cpu_retry = MagicMock(return_value=True)
        gpu_help = MagicMock()
        tray = SystemTray(
            enabled=False,
            model_error=lambda: True,
            on_use_cpu=cpu_retry,
            on_gpu_help=gpu_help,
        )
        with (
            patch.object(tray, "_start_recovery_action", side_effect=lambda action: action()),
            patch("tkinter.messagebox.askyesno", return_value=True),
        ):
            tray._confirm_cpu_retry()
            tray._start_recovery_action(tray.on_gpu_help)
        cpu_retry.assert_called_once_with()
        gpu_help.assert_called_once_with()

    def test_stop_is_safe_without_start(self):
        tray = SystemTray(enabled=False)
        tray.stop()  # must not raise
        assert tray._icon is None
