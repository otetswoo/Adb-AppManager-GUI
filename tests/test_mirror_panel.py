"""Tests for the inline Device screen panel."""

from PyQt5.QtCore import QObject, pyqtSignal

from src.android_manager.core.adb_controller import AdbController
from src.android_manager.ui import mirror_panel as mp
from src.android_manager.ui.mirror_panel import MirrorPanel
from src.android_manager.utils.i18n import get_strings


def _panel(monkeypatch, scrcpy="/usr/bin/scrcpy"):
    monkeypatch.setattr(mp, "scrcpy_binary", lambda: scrcpy)
    panel = MirrorPanel(AdbController(), get_strings("en"))
    panel.set_device("emulator-5554", "Pixel 7 · Android 14")
    return panel


def test_mirror_panel_options_and_command_preview(qapp, monkeypatch):
    panel = _panel(monkeypatch)
    try:
        preview = panel.command_preview()
        assert "--serial=emulator-5554" in preview
        assert "--video-bit-rate=2M" in preview
        assert "--max-size=720" in preview

        assert panel.options_frame.isHidden()
        assert not panel.show_btn.isHidden()
        assert panel.stop_btn.isHidden()
        assert panel.show_btn.isEnabled()
        assert panel.hint_label.isHidden()

        panel.options_toggle.click()
        assert not panel.options_frame.isHidden()
        panel.options_toggle.click()
        assert panel.options_frame.isHidden()
    finally:
        panel.close()


def test_mirror_panel_scrcpy_missing_disables_show(qapp, monkeypatch):
    panel = _panel(monkeypatch, scrcpy=None)
    try:
        assert panel.show_btn.isEnabled() is False
        assert not panel.hint_label.isHidden()
        assert panel.command_preview().startswith("scrcpy ")
    finally:
        panel.close()


class _FakeSession(QObject):
    started_session = pyqtSignal()
    failed = pyqtSignal(str)
    finished_session = pyqtSignal(int)
    finished = pyqtSignal()
    instances = []

    def __init__(self, options, parent=None):
        super().__init__(parent)
        self.options = options
        self.running = True
        self.stopped = False
        _FakeSession.instances.append(self)

    def start(self):
        self.started_session.emit()

    def isRunning(self):
        return self.running and not self.stopped

    def stop(self):
        self.stopped = True

    def wait(self, timeout_ms=0):
        return True


def test_mirror_panel_start_and_stop(qapp, monkeypatch):
    _FakeSession.instances = []
    monkeypatch.setattr(mp, "ScrcpySession", _FakeSession)
    panel = _panel(monkeypatch)
    try:
        panel.show_btn.click()
        session = _FakeSession.instances[-1]
        assert session.options.serial == "emulator-5554"
        assert panel._active is True
        assert panel.status_label.text() == get_strings("en")["mirror_running_separate"]
        assert not panel.stop_btn.isHidden()
        assert panel.show_btn.isHidden()
        assert not panel.screen_off_check.isEnabled()
        assert not panel.bitrate_combo.isEnabled()

        panel.stop_btn.click()
        assert session.stopped is True
        assert panel._active is False
        assert panel.status_label.text() == get_strings("en")["mirror_stopped"]
        assert not panel.show_btn.isHidden()
        assert panel.stop_btn.isHidden()
        assert panel.screen_off_check.isEnabled()
        assert panel.bitrate_combo.isEnabled()
    finally:
        panel.close()


def test_mirror_panel_set_device_stops_session(qapp, monkeypatch):
    _FakeSession.instances = []
    monkeypatch.setattr(mp, "ScrcpySession", _FakeSession)
    panel = _panel(monkeypatch)
    try:
        panel.show_btn.click()
        session = _FakeSession.instances[-1]
        assert panel._active is True
        panel.set_device("192.168.1.50:5555", "Other device")
        assert session.stopped is True
        assert panel._active is False
        assert panel.device == "192.168.1.50:5555"
        assert panel.status_label.text() == ""
    finally:
        panel.close()
