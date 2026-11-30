# MIT License — Copyright (c) 2025 drajb & Rohit Burani
# Ported and adapted for Kural
"""Windows system tray icon with status indicator and context menu.

Gracefully degrades to a no-op if pystray or Pillow are not installed, allowing
Kural to run in lightweight console mode without forcing UI dependencies.
"""

import contextlib
import logging
import threading
from collections.abc import Callable

logger = logging.getLogger(__name__)


class SystemTray:
    """System tray controller displaying status and providing quick actions."""

    def __init__(
        self,
        on_toggle_dictation: Callable[[], None] | None = None,
        on_toggle_command: Callable[[], None] | None = None,
        on_paste_last: Callable[[], None] | None = None,
        on_retry_last: Callable[[], None] | None = None,
        on_toggle_incognito: Callable[[], None] | None = None,
        is_incognito: Callable[[], bool] | None = None,
        on_open_history: Callable[[], None] | None = None,
        on_open_cheat_sheet: Callable[[], None] | None = None,
        on_open_settings: Callable[[], None] | None = None,
        on_exit: Callable[[], None] | None = None,
        enabled: bool = True,
        model_error: Callable[[], bool] | None = None,
        on_use_cpu: Callable[[], bool] | None = None,
        on_gpu_help: Callable[[], None] | None = None,
    ):
        self.on_toggle_dictation = on_toggle_dictation
        self.on_toggle_command = on_toggle_command
        self.on_paste_last = on_paste_last
        self.on_retry_last = on_retry_last
        self.on_toggle_incognito = on_toggle_incognito
        self.is_incognito = is_incognito or (lambda: False)
        self.on_open_history = on_open_history
        self.on_open_cheat_sheet = on_open_cheat_sheet
        self.on_open_settings = on_open_settings
        self.on_exit = on_exit
        self.enabled = enabled
        self.model_error = model_error or (lambda: False)
        self.on_use_cpu = on_use_cpu
        self.on_gpu_help = on_gpu_help

        self._icon = None
        self._thread = None
        self._running = False
        self._available = self._check_tray_available()
        self._recovery_lock = threading.Lock()

    def notify_model_unavailable(self) -> None:
        """Tell the user where to recover without using the transcript clipboard."""

        def notify() -> None:
            from tkinter import messagebox

            messagebox.showwarning(
                "Kural speech recognition unavailable",
                "Whisper could not start. Use the Kural tray menu to retry on CPU for this "
                "session, open Settings, or read GPU setup guidance. See kural.log for details.",
            )

        if self._available:
            self._start_recovery_action(notify)

    def _start_recovery_action(self, action: Callable[[], None]) -> None:
        if not self.model_error() or not self._recovery_lock.acquire(blocking=False):
            return

        def run() -> None:
            try:
                action()
            except Exception:
                logger.exception("Could not complete tray recovery action")
            finally:
                self._recovery_lock.release()

        try:
            threading.Thread(target=run, daemon=True, name="tray-model-recovery").start()
        except Exception:
            self._recovery_lock.release()
            raise

    def _confirm_cpu_retry(self) -> None:
        from tkinter import messagebox

        if (
            self.on_use_cpu
            and messagebox.askyesno(
                "Retry Kural on CPU?",
                "Use CPU (int8) for this session? Loading may take a few minutes and may download "
                "the selected Whisper model if it isn't cached. Saved settings will not change.",
            )
            and not self.on_use_cpu()
            and self._running
        ):
            messagebox.showerror("Kural CPU startup failed", "See kural.log for details.")

    def update_menu(self) -> None:
        """Refresh tray menu to update checkmark and recovery states."""
        if self._icon and self._running:
            with contextlib.suppress(Exception):
                self._icon.update_menu()

    def _check_tray_available(self) -> bool:
        if not self.enabled:
            return False
        try:
            import PIL.Image  # noqa
            import pystray  # noqa

            return True
        except ImportError:
            logger.info("pystray or Pillow not installed; system tray disabled")
            return False

    def is_available(self) -> bool:
        """Return whether the tray can be started."""
        return self._available

    def start(self) -> None:
        """Launch the system tray icon on a background thread."""
        if not self._available or self._running:
            return

        self._running = True
        self._thread = threading.Thread(target=self._run_tray_loop, daemon=True, name="system-tray")
        self._thread.start()

    def stop(self) -> None:
        """Stop and remove the system tray icon."""
        self._running = False
        if self._icon:
            with contextlib.suppress(Exception):
                self._icon.stop()
            self._icon = None
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._thread = None

    def _create_icon_image(self, color=(63, 185, 80)):
        """Generate a clean 16x16 icon bitmap."""
        from PIL import Image, ImageDraw

        image = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.ellipse((1, 1, 14, 14), fill=color, outline=(255, 255, 255, 180))
        return image

    def _run_tray_loop(self) -> None:
        try:
            import pystray

            image = self._create_icon_image()
            menu = pystray.Menu(
                pystray.MenuItem("Kural — Voice Typing", lambda: None, enabled=False),
                pystray.MenuItem(
                    "Speech recognition unavailable",
                    lambda: None,
                    enabled=False,
                    visible=lambda item: self.model_error(),
                ),
                pystray.MenuItem(
                    "Use CPU (int8) and retry...",
                    lambda icon, item: self._start_recovery_action(self._confirm_cpu_retry),
                    visible=lambda item: self.model_error() and self.on_use_cpu is not None,
                ),
                pystray.MenuItem(
                    "GPU setup guidance...",
                    lambda icon, item: (
                        self._start_recovery_action(self.on_gpu_help) if self.on_gpu_help else None
                    ),
                    visible=lambda item: self.model_error() and self.on_gpu_help is not None,
                ),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(
                    "Dictate (Ctrl+Space)",
                    lambda icon, item: (
                        self.on_toggle_dictation() if self.on_toggle_dictation else None
                    ),
                    enabled=lambda item: not self.model_error(),
                ),
                pystray.MenuItem(
                    "Voice Command (Ctrl+Shift+Space)",
                    lambda icon, item: self.on_toggle_command() if self.on_toggle_command else None,
                    enabled=lambda item: not self.model_error(),
                ),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(
                    "Paste last dictation",
                    lambda icon, item: self.on_paste_last() if self.on_paste_last else None,
                ),
                pystray.MenuItem(
                    "Retry last recording",
                    lambda icon, item: self.on_retry_last() if self.on_retry_last else None,
                    enabled=lambda item: not self.model_error(),
                ),
                pystray.MenuItem(
                    "Incognito (save nothing)",
                    lambda icon, item: (
                        self.on_toggle_incognito() if self.on_toggle_incognito else None
                    ),
                    checked=lambda item: self.is_incognito(),
                ),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(
                    "History...",
                    lambda icon, item: self.on_open_history() if self.on_open_history else None,
                ),
                pystray.MenuItem(
                    "Cheat Sheet...",
                    lambda icon, item: (
                        self.on_open_cheat_sheet() if self.on_open_cheat_sheet else None
                    ),
                ),
                pystray.MenuItem(
                    "Settings...",
                    lambda icon, item: self.on_open_settings() if self.on_open_settings else None,
                ),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(
                    "Exit", lambda icon, item: self.on_exit() if self.on_exit else self.stop()
                ),
            )

            self._icon = pystray.Icon("kural", image, "Kural — Speech Recognition", menu)
            self._icon.run()
        except Exception as e:
            logger.warning(f"System tray run failed: {e}")
            self._available = False
