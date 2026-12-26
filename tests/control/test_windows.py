"""Tests for kural.control.windows — mocked window management without OS side-effects."""

import ctypes
from unittest.mock import patch

import pytest

from kural.control.windows import (
    SW_MAXIMIZE,
    SW_MINIMIZE,
    WM_CLOSE,
    WindowInfo,
    close_window,
    focus_window,
    set_window_state,
)


class TestWindowListingAndFocus:
    def test_focus_window_matches_and_brings_foreground(self):
        fake_wins = [
            WindowInfo(hwnd=1001, title="Untitled - Notepad", exe="notepad.exe"),
            WindowInfo(hwnd=1002, title="Google Chrome", exe="chrome.exe"),
        ]
        with (
            patch("kural.control.windows.list_windows", return_value=fake_wins),
            patch("ctypes.windll.user32.SwitchToThisWindow") as mock_switch,
            patch("ctypes.windll.user32.IsIconic", return_value=False),
        ):
            title = focus_window("notepad")
            assert title == "Untitled - Notepad"
            mock_switch.assert_called_once_with(1001, True)

    def test_focus_window_nonexistent_returns_none(self):
        with patch("kural.control.windows.list_windows", return_value=[]):
            assert focus_window("calculator") is None

    def test_focus_window_skips_protected_processes(self):
        fake_wins = [WindowInfo(hwnd=999, title="Task Manager", exe="Taskmgr.exe")]
        with patch("kural.control.windows.list_windows", return_value=fake_wins):
            assert focus_window("taskmgr") is None


class TestCloseWindow:
    def test_graceful_close_posts_wm_close(self):
        fake_wins = [WindowInfo(hwnd=2001, title="Document - WordPad", exe="wordpad.exe")]
        with (
            patch("kural.control.windows.list_windows", return_value=fake_wins),
            patch("ctypes.windll.user32.PostMessageW") as mock_post,
        ):
            ok, msg = close_window("wordpad")
            assert ok is True
            assert "Closing Document - WordPad" in msg
            mock_post.assert_called_once_with(2001, WM_CLOSE, 0, 0)

    def test_close_window_refuses_protected_process(self):
        ok, msg = close_window("explorer.exe")
        assert ok is False
        assert "protected" in msg

    def test_close_window_not_found(self):
        with patch("kural.control.windows.list_windows", return_value=[]):
            ok, msg = close_window("vlc")
            assert ok is False
            assert "no open window" in msg.lower()


class TestWindowState:
    def test_minimize_calls_show_window(self):
        with (
            patch("ctypes.windll.user32.GetForegroundWindow", return_value=5001),
            patch("ctypes.windll.user32.ShowWindow") as mock_show,
        ):
            ok, msg = set_window_state("minimize")
            assert ok is True
            mock_show.assert_called_once_with(5001, SW_MINIMIZE)

    def test_maximize_calls_show_window(self):
        with (
            patch("ctypes.windll.user32.GetForegroundWindow", return_value=5001),
            patch("ctypes.windll.user32.ShowWindow") as mock_show,
        ):
            ok, msg = set_window_state("maximize")
            assert ok is True
            mock_show.assert_called_once_with(5001, SW_MAXIMIZE)

    def test_snap_left_simulates_keys(self):
        with (
            patch("ctypes.windll.user32.GetForegroundWindow", return_value=5001),
            patch("ctypes.windll.user32.keybd_event") as mock_keybd,
        ):
            ok, msg = set_window_state("snap_left")
            assert ok is True
            assert mock_keybd.call_count >= 2

    def test_type_text_at_caret_calls_send_input(self):
        from kural.control.windows import type_text_at_caret

        with (
            patch(
                "ctypes.windll.user32.SendInput", side_effect=lambda count, *_: count
            ) as mock_send,
            patch("kural.control.windows.check_foreground_elevation", return_value=(False, "")),
            patch("sys.platform", "win32"),
        ):
            ok = type_text_at_caret("Tamil குரல்\n")
            assert ok is True
            assert mock_send.call_count >= 10

    def test_type_text_reports_zero_sendinput_events_as_failure(self):
        from kural.control.windows import type_text_at_caret

        with (
            patch("ctypes.windll.user32.SendInput", return_value=0) as send_input,
            patch("kural.control.windows.check_foreground_elevation", return_value=(False, "")),
            patch("sys.platform", "win32"),
            patch("time.sleep"),
        ):
            assert type_text_at_caret("a") is False

        send_input.assert_called_once()

    def test_type_text_input_struct_has_native_sendinput_size(self):
        # Regression: the INPUT union must include the largest native member
        # (MOUSEINPUT). A keyboard-only union shrank cbSize to 32 bytes on
        # 64-bit Windows, so SendInput rejected every call with
        # ERROR_INVALID_PARAMETER (87) and inserted no events.
        from kural.control.windows import type_text_at_caret

        class _ReferenceMouseInput(ctypes.Structure):
            _fields_ = [
                ("dx", ctypes.c_long),
                ("dy", ctypes.c_long),
                ("mouseData", ctypes.c_ulong),
                ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong),
                ("dwExtraInfo", ctypes.c_size_t),
            ]

        captured = {}

        def capture_sendinput(count, inputs, size):
            captured["cb_size"] = int(size)
            captured["input_type"] = type(inputs[0])
            captured["union_size"] = ctypes.sizeof(inputs[0].u)
            return count

        with (
            patch("ctypes.windll.user32.SendInput", side_effect=capture_sendinput),
            patch("kural.control.windows.check_foreground_elevation", return_value=(False, "")),
            patch("sys.platform", "win32"),
            patch("time.sleep"),
        ):
            assert type_text_at_caret("a") is True

        # The union must be wide enough for MOUSEINPUT, the largest member.
        assert captured["union_size"] >= ctypes.sizeof(_ReferenceMouseInput)
        # cbSize must equal the full INPUT struct that SendInput validates.
        assert captured["cb_size"] == ctypes.sizeof(captured["input_type"])
        # Exact x64 ABI value the OS accepts; 32 was rejected with error 87.
        if ctypes.sizeof(ctypes.c_size_t) == 8:
            assert captured["cb_size"] == 40

    def test_type_text_releases_accepted_keydown_after_partial_sendinput(self):
        from kural.control.windows import type_text_at_caret

        accepted_events = []

        def short_sendinput(count, inputs, _size):
            events = [
                (int(item.u.ki.wVk), int(item.u.ki.wScan), int(item.u.ki.dwFlags))
                for item in inputs
            ]
            if events[0][2] & 0x0002:
                # The helper's cleanup key-up succeeds fully.
                accepted_events.extend(events)
                return count
            accepted = min(1, count)
            accepted_events.extend(events[:accepted])
            return accepted

        with (
            patch("ctypes.windll.user32.SendInput", side_effect=short_sendinput) as send_input,
            patch("kural.control.windows.check_foreground_elevation", return_value=(False, "")),
            patch("sys.platform", "win32"),
            patch("time.sleep"),
        ):
            assert type_text_at_caret("ab") is False

        # One accepted Unicode key-down must be balanced with its matching key-up.
        assert len(accepted_events) == 2
        assert accepted_events[0][2] == 0x0004
        assert accepted_events[1] == (accepted_events[0][0], accepted_events[0][1], 0x0004 | 0x0002)
        assert send_input.call_count == 2  # Initial partial batch plus matching key-up only.

    @pytest.mark.parametrize(("accepted", "expected_cleanup"), [(2, 0), (3, 1)])
    def test_type_text_releases_only_keys_still_down(self, accepted, expected_cleanup):
        from kural.control.windows import type_text_at_caret

        counts = []

        def short_first_sendinput(count, _inputs, _size):
            counts.append(count)
            return accepted if len(counts) == 1 else count

        with (
            patch("ctypes.windll.user32.SendInput", side_effect=short_first_sendinput),
            patch("kural.control.windows.check_foreground_elevation", return_value=(False, "")),
            patch("sys.platform", "win32"),
            patch("time.sleep"),
        ):
            # A character outside the BMP is two down/up pairs in one batch.
            assert type_text_at_caret("\U0001f600") is False

        assert counts == [4] + [1] * expected_cleanup

    def test_type_text_normalizes_all_newline_forms_to_one_enter(self):
        from kural.control.windows import type_text_at_caret

        cases = [("\n", 1), ("\r\n", 1), ("\r", 1), ("\r\r\n", 2)]
        for newline, expected_enters in cases:
            events = []

            def record_input(_count, inputs, _size, captured=events):
                for item in inputs:
                    key = item.u.ki
                    captured.append((int(key.wVk), int(key.wScan), int(key.dwFlags)))
                return len(inputs)

            with (
                patch("ctypes.windll.user32.SendInput", side_effect=record_input),
                patch(
                    "kural.control.windows.check_foreground_elevation",
                    return_value=(False, ""),
                ),
                patch("sys.platform", "win32"),
                patch("time.sleep"),
            ):
                assert type_text_at_caret(f"குரல்{newline}தமிழ்") is True

            enter_events = [event for event in events if event[0] == 0x0D]
            unicode_events = [event for event in events if event[2] & 0x0004]
            assert len(enter_events) == expected_enters * 2
            assert len(unicode_events) == len("குரல்தமிழ்".encode("utf-16-le")) // 2 * 2
            assert all(event[2] & 0x0002 for event in events[1::2])

    def test_insert_text_at_caret_fallback_on_clipboard_error(self):
        from unittest.mock import MagicMock

        from kural.control.windows import insert_text_at_caret

        fake_pyperclip = MagicMock()
        fake_pyperclip.copy.side_effect = Exception("Clipboard locked")

        with (
            patch.dict("sys.modules", {"pyperclip": fake_pyperclip}),
            patch("kural.control.windows.type_text_at_caret", return_value=True) as mock_type,
            patch("kural.control.windows.check_foreground_elevation", return_value=(False, "")),
            patch("sys.platform", "win32"),
        ):
            ok = insert_text_at_caret("Fallback test", delivery_method="paste")
            assert ok is True
            mock_type.assert_called_once_with("Fallback test")

    def test_insert_text_at_caret_copy_only(self):
        from unittest.mock import MagicMock

        from kural.control.windows import insert_text_at_caret

        fake_pyperclip = MagicMock()

        with (
            patch.dict("sys.modules", {"pyperclip": fake_pyperclip}),
            patch("kural.control.windows.type_text_at_caret") as mock_type,
        ):
            ok = insert_text_at_caret("Copy only speech", delivery_method="copy")
            assert ok is True
            fake_pyperclip.copy.assert_called_once_with("Copy only speech")
            mock_type.assert_not_called()

    def test_insert_text_at_caret_without_restore(self):
        from unittest.mock import MagicMock

        from kural.control.windows import insert_text_at_caret

        fake_pyperclip = MagicMock()
        fake_pyperclip.paste.return_value = "Prior clipboard item"

        with (
            patch.dict("sys.modules", {"pyperclip": fake_pyperclip}),
            patch("kural.control.windows.check_foreground_elevation", return_value=(False, "")),
            patch("ctypes.windll.user32.keybd_event") as mock_keybd,
            patch("threading.Thread") as mock_thread,
            patch("sys.platform", "win32"),
        ):
            ok = insert_text_at_caret(
                "Dictated text", delivery_method="paste", restore_clipboard=False
            )
            assert ok is True
            # Copied dictated text
            fake_pyperclip.copy.assert_called_once_with("Dictated text")
            # Sent Ctrl+V
            assert mock_keybd.call_count >= 4
            # Restore thread was NOT spawned
            mock_thread.assert_not_called()

    def test_get_foreground_hwnd(self):
        from kural.control.windows import get_foreground_hwnd

        with (
            patch("sys.platform", "win32"),
            patch("ctypes.windll.user32.GetForegroundWindow", return_value=12345),
        ):
            assert get_foreground_hwnd() == 12345

    def test_restore_foreground_window(self):
        from kural.control.windows import restore_foreground_window

        with (
            patch("sys.platform", "win32"),
            patch("ctypes.windll.user32.IsWindow", return_value=True),
            patch("ctypes.windll.user32.IsIconic", return_value=True),
            patch("ctypes.windll.user32.ShowWindow") as mock_show,
            patch("ctypes.windll.user32.SwitchToThisWindow") as mock_switch,
            patch("kural.control.windows.get_foreground_hwnd", return_value=12345),
        ):
            ok = restore_foreground_window(12345, delay=0.0)
            assert ok is True
            mock_show.assert_called_once_with(12345, 9)  # SW_RESTORE = 9
            mock_switch.assert_called_once_with(12345, True)

    def test_restore_foreground_window_refused(self):
        from kural.control.windows import restore_foreground_window

        with (
            patch("sys.platform", "win32"),
            patch("ctypes.windll.user32.IsWindow", return_value=True),
            patch("ctypes.windll.user32.IsIconic", return_value=False),
            patch("ctypes.windll.user32.SwitchToThisWindow"),
            patch("kural.control.windows.get_foreground_hwnd", return_value=2002),
        ):
            assert restore_foreground_window(12345, delay=0.0) is False

    def test_restore_foreground_window_invalid(self):
        from kural.control.windows import restore_foreground_window

        with (
            patch("sys.platform", "win32"),
            patch("ctypes.windll.user32.IsWindow", return_value=False),
        ):
            ok = restore_foreground_window(99999, delay=0.0)
            assert ok is False
