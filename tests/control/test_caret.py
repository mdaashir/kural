"""Tests for reading the text before the caret, against real hidden Win32 controls.

The windows belong to the test process and are never shown, so nothing of the
user's is read. No mic, GPU, model or network is needed.
"""

import ctypes
import ctypes.wintypes as wintypes
import sys
from collections.abc import Callable, Iterator
from unittest.mock import patch

import pytest

from kural.control.windows import get_text_before_caret

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="needs real Win32 controls")

ES_MULTILINE = 0x0004
ES_PASSWORD = 0x0020
EM_SETSEL = 0x00B1
EM_SETLIMITTEXT = 0x00C5
WM_SETTEXT = 0x000C
END = 10**6


@pytest.fixture
def read_from() -> Iterator[Callable[..., str | None]]:
    """Create a hidden control holding `text` and read what precedes its caret."""
    ctypes.WinDLL("msftedit")  # Registers the RICHEDIT50W class.
    user32 = ctypes.WinDLL("user32")
    user32.CreateWindowExW.argtypes = (
        [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
        + [ctypes.c_int] * 4
        + [wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
    )
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.DestroyWindow.argtypes = [wintypes.HWND]
    handles = []

    def read(cls: str, text: str, style: int = 0, caret: int = END, **kwargs) -> str | None:
        hwnd = user32.CreateWindowExW(0, cls, None, style, 0, 0, 300, 200, None, None, None, None)
        assert hwnd, f"could not create a {cls} window"
        handles.append(hwnd)
        buf = ctypes.create_unicode_buffer(text)
        user32.SendMessageW(hwnd, EM_SETLIMITTEXT, END, 0)
        user32.SendMessageW(hwnd, WM_SETTEXT, 0, ctypes.addressof(buf))
        user32.SendMessageW(hwnd, EM_SETSEL, caret, caret)
        with patch("kural.control.windows.get_foreground_hwnd", return_value=hwnd):
            return get_text_before_caret(**kwargs)

    yield read
    for hwnd in handles:
        user32.DestroyWindow(hwnd)


@pytest.mark.parametrize("cls", ["EDIT", "RICHEDIT50W"])
class TestStandardTextBoxes:
    def test_reads_text_before_the_caret(self, read_from, cls):
        assert read_from(cls, "Hello world", caret=5) == "Hello"

    def test_empty_box_is_known_to_be_empty(self, read_from, cls):
        assert read_from(cls, "") == ""

    def test_password_box_is_never_read(self, read_from, cls):
        assert read_from(cls, "secret", style=ES_PASSWORD) is None

    def test_limits_the_context_length(self, read_from, cls):
        assert read_from(cls, "abcdefgh", max_chars=3) == "fgh"

    def test_counts_emoji_as_two_positions(self, read_from, cls):
        # One emoji is two UTF-16 units, so the caret after "a " is at 4.
        assert read_from(cls, "\U0001f600a tail", caret=4) == "\U0001f600a "


def test_edit_multiline_keeps_all_earlier_lines(read_from):
    text = "one\r\ntwo\r\nthree end"
    assert read_from("EDIT", text, style=ES_MULTILINE) == text


def test_richedit_multiline_is_not_cut_short(read_from):
    # RichEdit returns CRLF but counts each line break as one position.
    result = read_from("RICHEDIT50W", "one\r\ntwo\r\nthree end", style=ES_MULTILINE)
    assert result == "one\ntwo\nthree end"


def test_window_that_is_not_a_text_box_is_unknown(read_from):
    # Browsers and custom-drawn apps would otherwise report their window title.
    assert read_from("STATIC", "My Browser - Page title") is None


@pytest.mark.parametrize("cls", ["EDIT", "RICHEDIT50W"])
def test_box_too_long_for_16_bit_positions_is_unknown(read_from, cls):
    # A plain Edit control wraps the position instead of reporting an error.
    assert read_from(cls, "x" * 70_000, style=ES_MULTILINE) is None
