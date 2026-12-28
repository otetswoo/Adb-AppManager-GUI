"""Tests for the camera / webcam panel and scrcpy camera command builder."""

from pathlib import Path
from types import SimpleNamespace

from PyQt5.QtCore import QObject, pyqtSignal

from src.android_manager.core import scrcpy_controller as sc
from src.android_manager.core.adb_controller import AdbController
from src.android_manager.core.scrcpy_controller import (
    CameraOptions,
    build_camera_command,
)
from src.android_manager.ui import camera_panel as cp
from src.android_manager.ui.camera_panel import CameraPanel
from src.android_manager.ui.main_window import MainWindow
from src.android_manager.utils.i18n import get_strings


def test_build_camera_command_full():
    options = CameraOptions(
        serial="emulator-5554",
        facing="front",
        resolution="1280x720",
        orientation=180,
        fps=60,
        audio=True,
        audio_source="output",
        audio_playback=False,
        record_path="/tmp/cam.mp4",
        v4l2_sink="/dev/video2",
        window_title="Cam",
    )
    command = build_camera_command(options, "/usr/bin/scrcpy")
    assert command[0] == "/usr/bin/scrcpy"
    assert "--serial=emulator-5554" in command
    assert "--video-source=camera" in command
    assert "--camera-facing=front" in command
    assert "--camera-size=1280x720" in command
    assert "--orientation=180" in command
    assert "--camera-fps=60" in command
    assert "--audio-source=output" in command
    assert "--no-audio-playback" in command
    assert "--record=/tmp/cam.mp4" in command
    assert "--v4l2-sink=/dev/video2" in command
    assert "--window-title=Cam" in command


def test_build_camera_command_without_audio_and_v4l2():
    options = CameraOptions(serial="dev-1", audio=False)
    command = build_camera_command(options, "scrcpy")
    assert "--orientation=90" in command
    assert "--no-audio" in command
    assert "--audio-source=mic" not in command
    assert all(not item.startswith("--v4l2-sink") for item in command)
    assert all(not item.startswith("--camera-size") for item in command)


def test_scrcpy_supports_v4l2(monkeypatch):
    sc.scrcpy_supports_v4l2.cache_clear()
    monkeypatch.setattr(
        sc.subprocess, "run",
        lambda *args, **kwargs: SimpleNamespace(
            stdout="    --v4l2-sink=/dev/videoN\n", stderr=""
        ),
    )
    assert sc.scrcpy_supports_v4l2("/tmp/test-scrcpy-v4l2-a") is True

    sc.scrcpy_supports_v4l2.cache_clear()
    monkeypatch.setattr(
        sc.subprocess, "run",
        lambda *args, **kwargs: SimpleNamespace(stdout="", stderr="error"),
    )
    assert sc.scrcpy_supports_v4l2("/tmp/test-scrcpy-v4l2-b") is False


def _panel(monkeypatch, supported=True, devices=("/dev/video9",), scrcpy="/usr/bin/scrcpy"):
    monkeypatch.setattr(cp, "scrcpy_binary", lambda: scrcpy)
    monkeypatch.setattr(cp, "scrcpy_supports_v4l2", lambda path: supported)
    monkeypatch.setattr(cp, "v4l2loopback_devices", lambda: list(devices))
    monkeypatch.setattr(cp, "device_android_version", lambda serial: (33, "14"))
    panel = CameraPanel(AdbController(), get_strings("en"))
    panel.set_device("emulator-5554", "Pixel 7")
    return panel


def test_camera_panel_options_and_command_preview(qapp, monkeypatch):
    panel = _panel(monkeypatch)
    try:
        assert panel.options_frame.isHidden()
        assert not panel.start_btn.isHidden()
        assert panel.stop_btn.isHidden()
        assert panel.start_btn.isEnabled()
        assert panel.hint_label.isHidden()

        preview = panel.command_preview()
        assert "--video-source=camera" in preview
        assert "--serial=emulator-5554" in preview
        assert "--camera-facing=back" in preview
        assert "--orientation=90" in preview
        assert "--camera-fps=30" in preview
        assert "--audio-source=mic" in preview
        assert "--no-audio" not in preview
        assert "--no-audio-playback" not in preview
        assert "--max-size" not in preview

        panel.options_toggle.click()
        assert not panel.options_frame.isHidden()

        panel.facing_combo.setCurrentIndex(panel.facing_combo.findData("front"))
        assert "--orientation=270" in panel.command_preview()
        panel.orientation_combo.setCurrentIndex(
            panel.orientation_combo.findData(180)
        )
        panel.resolution_combo.setCurrentIndex(
            panel.resolution_combo.findData("1280x720")
        )
        panel.fps_combo.setCurrentIndex(panel.fps_combo.findData(60))
        panel.audio_source_combo.setCurrentIndex(
            panel.audio_source_combo.findData("output")
        )
        panel.listen_check.setChecked(False)
        panel.record_edit.setText("/tmp/record.mp4")
        panel.v4l2_edit.setText("/dev/video9")

        preview = panel.command_preview()
        assert "--camera-facing=front" in preview
        assert "--camera-size=1280x720" in preview
        assert "--orientation=180" in preview
        assert "--camera-fps=60" in preview
        assert "--audio-source=output" in preview
        assert "--no-audio-playback" in preview
        assert "--record=/tmp/record.mp4" in preview
        assert "--v4l2-sink=/dev/video9" in preview
        assert "Virtual camera: /dev/video9" in panel.v4l2_hint.text()

        panel.audio_check.setChecked(False)
        assert not panel.audio_source_combo.isEnabled()
        assert not panel.listen_check.isEnabled()
        preview = panel.command_preview()
        assert "--no-audio" in preview
        assert "--audio-source=" not in preview
        assert "--no-audio-playback" not in preview
    finally:
        panel.close()


def test_camera_panel_unsupported_v4l2(qapp, monkeypatch):
    panel = _panel(monkeypatch, supported=False, devices=())
    try:
        assert panel.v4l2_check.isEnabled() is False
        assert panel.v4l2_check.isChecked() is False
        assert panel.v4l2_hint.text() == get_strings("en")["camera_v4l2_unsupported"]
        assert "--v4l2-sink" not in panel.command_preview()
    finally:
        panel.close()


def test_camera_panel_missing_loopback_blocks_v4l2_start(qapp, monkeypatch):
    _FakeCameraSession.instances = []
    monkeypatch.setattr(cp, "ScrcpySession", _FakeCameraSession)
    panel = _panel(monkeypatch, supported=True, devices=())
    try:
        assert panel.v4l2_check.isEnabled() is True
        assert panel.v4l2_check.isChecked() is False
        assert panel.v4l2_hint.text() == get_strings("en")["camera_v4l2_hint"]

        panel.v4l2_check.setChecked(True)
        panel.v4l2_edit.setText("/dev/video-does-not-exist")
        panel.start_btn.click()
        assert _FakeCameraSession.instances == []
        assert panel.status_label.text() == get_strings("en")["camera_v4l2_hint"]
    finally:
        panel.close()


class _FakeCameraSession(QObject):
    log = pyqtSignal(str)
    started_session = pyqtSignal()
    failed = pyqtSignal(str)
    finished_session = pyqtSignal(int)
    finished = pyqtSignal()
    instances = []

    def __init__(self, options, parent=None, command_builder=None):
        super().__init__(parent)
        self.options = options
        self.command_builder = command_builder
        self.running = True
        self.stopped = False
        _FakeCameraSession.instances.append(self)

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


def test_camera_panel_start_stop_webcam_and_device_change(qapp, monkeypatch, tmp_path):
    _FakeCameraSession.instances = []
    monkeypatch.setattr(cp, "ScrcpySession", _FakeCameraSession)
    sink = tmp_path / "video9"
    sink.write_text("", encoding="utf-8")
    panel = _panel(monkeypatch, supported=True, devices=(str(sink),))
    try:
        assert panel.v4l2_check.isChecked() is True
        assert panel.v4l2_edit.text() == str(sink)
        panel.start_btn.click()
        session = _FakeCameraSession.instances[-1]
        assert session.command_builder is build_camera_command
        assert session.options.serial == "emulator-5554"
        assert session.options.v4l2_sink == str(sink)
        assert panel._active is True
        assert session.options.v4l2_sink in panel.status_label.text()
        assert not panel.stop_btn.isHidden()
        assert not panel.facing_combo.isEnabled()

        panel.stop_btn.click()
        assert session.stopped is True
        assert panel._active is False
        assert panel.status_label.text() == get_strings("en")["camera_stopped"]
        assert not panel.start_btn.isHidden()
        assert panel.stop_btn.isHidden()

        panel.start_btn.click()
        session2 = _FakeCameraSession.instances[-1]
        panel.set_device("192.168.1.50:5555", "Other")
        assert session2.stopped is True
        assert panel._active is False
        assert panel.device == "192.168.1.50:5555"
        assert panel.status_label.text() == ""
    finally:
        panel.close()


def test_camera_panel_rejects_old_android(qapp, monkeypatch):
    _FakeCameraSession.instances = []
    monkeypatch.setattr(cp, "ScrcpySession", _FakeCameraSession)
    panel = _panel(monkeypatch, supported=False, devices=())
    monkeypatch.setattr(cp, "device_android_version", lambda serial: (28, "9"))
    try:
        panel.start_btn.click()
        assert _FakeCameraSession.instances == []
        assert "Android 9" in panel.status_label.text()
        assert "Android 12+" in panel.status_label.text()
        assert panel.start_btn.isEnabled()
    finally:
        panel.close()


def test_device_page_creates_camera_panel(qapp, monkeypatch):
    monkeypatch.setattr(AdbController, "adb_available", staticmethod(lambda: False))
    monkeypatch.setattr(
        AdbController, "get_device_properties",
        lambda self, device, *args, **kwargs: None,
    )
    monkeypatch.setattr(cp, "scrcpy_binary", lambda: None)
    window = MainWindow()
    try:
        window.device_page.set_device("dev-1", "Pixel")
        assert window.device_page.camera_panel.device == "dev-1"
    finally:
        window.close()
