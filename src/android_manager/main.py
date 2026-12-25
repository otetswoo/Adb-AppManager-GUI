#!/usr/bin/env python3
"""Android App Manager - Main entry point.

GUI application for managing Android applications via ADB.
"""

import os
import sys

os.environ.setdefault("QT_AUTO_SCREEN_SCALE_FACTOR", "1")


def _prefer_x11_for_embedding() -> None:
    """Select the X11 platform plugin on GNOME Wayland when XWayland exists.

    In-window screen mirroring embeds the scrcpy window using
    ``QWindow.fromWinId``, which is only available with the X11 platform
    plugin. GNOME provides XWayland on a standard Wayland session, so xcb is
    selected by default when both DISPLAY and WAYLAND_DISPLAY are present,
    even if a distribution sets QT_QPA_PLATFORM=wayland globally. Set
    ADB_APP_NATIVE_WAYLAND=1 to keep the native Wayland backend (embedded
    mirroring will then be unavailable).
    """
    if os.environ.get("ADB_APP_NATIVE_WAYLAND") == "1":
        return
    platform = os.environ.get("QT_QPA_PLATFORM", "").strip().lower()
    if os.environ.get("WAYLAND_DISPLAY") and os.environ.get("DISPLAY"):
        if not platform or platform in ("wayland", "wayland-egl"):
            os.environ["QT_QPA_PLATFORM"] = "xcb"


_prefer_x11_for_embedding()

from PyQt5.QtCore import Qt  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

from .ui.main_window import MainWindow  # noqa: E402
from .utils.constants import APP_ID, APP_NAME, APP_VERSION, ORG_NAME  # noqa: E402


def main(argv=None) -> int:
    """Application entry point."""
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_ID)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName(ORG_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setStyle("Fusion")

    window = MainWindow()
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
