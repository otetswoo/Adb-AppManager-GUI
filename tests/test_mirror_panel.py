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
        assert "--video-bit-rate=8M" in preview
        assert "--max-size=1080" in preview
        assert "--keyboard=uhid" in preview

        panel.keyboard_combo.setCurrentIndex(panel.keyboard_combo.findData("sdk"))
        preview = panel.command_preview()
        assert "--keyboard=sdk" in preview
        assert "--prefer-text" in preview
        panel.keyboard_combo.setCurrentIndex(panel.keyboard_combo.findData("uhid"))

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


def test_mirror_panel_auto_quality_follows_connection(qapp, monkeypatch):
    panel = _panel(monkeypatch)
    try:
        assert panel.auto_quality_check.isChecked()
        assert not panel.bitrate_combo.isEnabled()
        assert not panel.size_combo.isEnabled()
        assert "--video-bit-rate=8M" in panel.command_preview()
        assert "--max-size=1080" in panel.command_preview()
        assert "USB" in panel.auto_quality_hint.text()

        panel.set_device("192.168.1.50:5555", "Wi-Fi device")
        assert "--video-bit-rate=2M" in panel.command_preview()
        assert "--max-size=720" in panel.command_preview()
        assert "Wi-Fi" in panel.auto_quality_hint.text()

        panel.auto_quality_check.setChecked(False)
        assert panel.bitrate_combo.isEnabled()
        assert panel.size_combo.isEnabled()
        assert panel.auto_quality_hint.isHidden()
        panel.bitrate_combo.setCurrentIndex(panel.bitrate_combo.findData("4M"))
        panel.size_combo.setCurrentIndex(panel.size_combo.findData(480))
        preview = panel.command_preview()
        assert "--video-bit-rate=4M" in preview
        assert "--max-size=480" in preview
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


def test_mirror_panel_keyboard_layout_actions(qapp, monkeypatch):
    panel = _panel(monkeypatch)
    calls = []

    def fake_run_shell(device, *args, timeout=30, callback=None, error_callback=None):
        calls.append((device, args))
        if callback is not None:
            callback("")

    monkeypatch.setattr(panel.adb, "run_shell", fake_run_shell)
    try:
        panel.keyboard_settings_btn.click()
        assert calls[-1] == (
            "emulator-5554",
            ("am", "start", "-a", "android.settings.HARD_KEYBOARD_SETTINGS"),
        )
        assert panel.status_label.text() == get_strings("en")[
            "mirror_keyboard_settings_opened"
        ]

        panel.switch_layout_btn.click()
        assert calls[-1] == (
            "emulator-5554",
            ("input", "keycombination", "113", "62"),
        )
        assert panel.status_label.text() == get_strings("en")[
            "mirror_keyboard_switch_ok"
        ]
    finally:
        panel.close()


class _FakeSession(QObject):
    log = pyqtSignal(str)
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

    def stop(self, force=False):
        self.stopped = True

    def stop_and_wait(self, timeout_ms=1500, kill_timeout_ms=1000):
        self.stop()
        return True

    def detach(self):
        pass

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
        assert panel.auto_quality_check.isEnabled()
        assert not panel.bitrate_combo.isEnabled()
        panel.auto_quality_check.setChecked(False)
        assert panel.bitrate_combo.isEnabled()
        assert panel.size_combo.isEnabled()
    finally:
        panel.close()


def test_mirror_panel_retries_with_software_encoder(qapp, monkeypatch):
    from PyQt5.QtTest import QTest

    _FakeSession.instances = []
    monkeypatch.setattr(mp, "ScrcpySession", _FakeSession)
    panel = _panel(monkeypatch)
    try:
        panel.show_btn.click()
        first = _FakeSession.instances[-1]
        assert first.options.video_encoder == ""
        first.log.emit("[server] DEBUG: Using video encoder: 'OMX.MTK.VIDEO.ENCODER.AVC'")
        first.log.emit(
            "[server] ERROR: Encoding error: android.media.MediaCodec$CodecException: start failed"
        )
        first.finished_session.emit(2)
        qapp.processEvents()
        assert panel.status_label.text() == get_strings("en")[
            "mirror_retrying_software"
        ]
        QTest.qWait(250)
        assert len(_FakeSession.instances) == 2
        second = _FakeSession.instances[-1]
        assert second.options.video_encoder == "OMX.google.h264.encoder"
        assert panel._active is True
        assert panel.status_label.text() == get_strings("en")[
            "mirror_running_software"
        ]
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
