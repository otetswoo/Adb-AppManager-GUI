#!/usr/bin/env python3
"""Android App Manager - Main entry point.

GUI application for managing Android applications via ADB.
"""

import os
import sys

os.environ.setdefault("QT_AUTO_SCREEN_SCALE_FACTOR", "1")


from PyQt5.QtCore import Qt  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

from .ui.main_window import MainWindow, load_app_icon  # noqa: E402
from .utils.constants import APP_ID, APP_NAME, APP_VERSION, ORG_NAME  # noqa: E402


def main(argv=None) -> int:
    """Application entry point."""
    # X11/XWayland WM_CLASS for dock/menu association (Qt XCB reads RESOURCE_NAME).
    os.environ.setdefault("RESOURCE_NAME", APP_ID)
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_ID)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName(ORG_NAME)
    app.setApplicationVersion(APP_VERSION)
    # Wayland app_id must match the installed desktop file name (adb-app-manager.desktop).
    try:
        app.setDesktopFileName(APP_ID)
    except AttributeError:
        pass
    app.setStyle("Fusion")
    icon = load_app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)

    window = MainWindow()
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
