"""AudioFlex launcher: python -m app.main [file]"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# A windowed app built with PyInstaller has no console: sys.stdout/stderr are None and any
# print or traceback would raise. Send them nowhere instead.
for _name in ("stdout", "stderr"):
    if getattr(sys, _name) is None:
        setattr(sys, _name, open(os.devnull, "w", encoding="utf-8"))  # noqa: SIM115

from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication

from .gui import theme
from .gui.icons import app_icon
from .gui.main_window import APP_NAME, MainWindow


class App(QApplication):
    """Handles macOS "Open With" / dropping a file on the Dock icon (a FileOpen event, not argv)."""

    window: MainWindow | None = None

    def event(self, e):
        if e.type() == QEvent.Type.FileOpen and self.window is not None and e.file():
            self.window.load(Path(e.file()))
            return True
        return super().event(e)


def main() -> int:
    app = App(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setDesktopFileName("audioflex")  # Wayland: ties the window to audioflex.desktop and its icon
    app.setWindowIcon(app_icon())
    theme.apply(app)
    win = MainWindow()
    win.show()
    app.window = win
    if "--selftest" in sys.argv[1:]:
        from .selftest import run
        return run(app, win)
    files = [Path(a) for a in sys.argv[1:] if not a.startswith("-") and Path(a).is_file()]
    if files:
        win.load(files[0])
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
