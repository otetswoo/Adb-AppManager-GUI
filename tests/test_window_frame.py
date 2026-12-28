"""Tests for the Adwaita-style frameless main window frame."""

from PyQt5.QtCore import QPoint, Qt

from src.android_manager.core.adb_controller import AdbController
from src.android_manager.ui.main_window import MainWindow, WindowRoot
from src.android_manager.utils.constants import APP_VERSION, THEME_DARK
from src.android_manager.utils.themes import THEMES, build_stylesheet


def _window(qapp, monkeypatch):
    monkeypatch.setattr(AdbController, "adb_available", staticmethod(lambda: False))
    monkeypatch.setattr(
        AdbController, "get_device_properties",
        lambda self, device, *args, **kwargs: None,
    )
    window = MainWindow()
    qapp.processEvents()
    return window


def test_main_window_has_adwaita_frameless_frame(qapp, monkeypatch):
    window = _window(qapp, monkeypatch)
    try:
        assert window.windowFlags() & Qt.FramelessWindowHint
        assert window.objectName() == "mainWindow"
        assert window.window_frame.objectName() == "windowFrame"
        assert window.header_bar.objectName() == "headerBar"
        assert window.status_bar.objectName() == "statusBar"
        assert window.version_label.text() == f"v{APP_VERSION}"
        assert isinstance(window.centralWidget(), WindowRoot)

        strings = window.strings
        assert window.min_btn.toolTip() == strings["window_minimize"]
        assert window.max_btn.toolTip() == strings["window_maximize"]
        assert window.close_btn.toolTip() == strings["window_close"]

        window.show()
        qapp.processEvents()
        window.min_btn.grab()
        window.max_btn.grab()
        window.close_btn.grab()
        window.toggle_maximize()
        qapp.processEvents()
        assert window.isMaximized() is True
        assert window.max_btn.toolTip() == strings["window_restore"]
        window.toggle_maximize()
        qapp.processEvents()
        assert window.isMaximized() is False
        assert window.max_btn.toolTip() == strings["window_maximize"]
    finally:
        window.close()


def test_window_root_detects_resize_edges(qapp, monkeypatch):
    window = _window(qapp, monkeypatch)
    try:
        root = window.centralWidget()
        root.resize(400, 300)
        top_left = root._edges_at(QPoint(0, 0))
        assert top_left & Qt.LeftEdge
        assert top_left & Qt.TopEdge
        right = root._edges_at(QPoint(399, 150))
        assert right == Qt.RightEdge
        bottom = root._edges_at(QPoint(200, 299))
        assert bottom == Qt.BottomEdge
        assert root._edges_at(QPoint(200, 150)) == 0
    finally:
        window.close()


def test_window_root_update_cursor_handles_all_edges(qapp, monkeypatch):
    window = _window(qapp, monkeypatch)
    try:
        root = window.centralWidget()
        root.resize(400, 300)
        for pos in (
            QPoint(200, 150),
            QPoint(0, 150),
            QPoint(399, 150),
            QPoint(200, 0),
            QPoint(200, 299),
            QPoint(0, 0),
            QPoint(399, 0),
            QPoint(0, 299),
            QPoint(399, 299),
        ):
            root._update_cursor(root._edges_at(pos))
    finally:
        window.close()


def test_adwaita_stylesheet_styles_window_frame():
    css = build_stylesheet(THEMES[THEME_DARK])
    assert "QFrame#windowFrame" in css
    assert "QFrame#statusBar" in css
    assert "QPushButton#windowButton" in css
    assert "border-radius: 12px" in css
