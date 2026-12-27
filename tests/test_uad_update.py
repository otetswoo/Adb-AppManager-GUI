"""Tests for updating the UAD package database from its upstream source."""

import json
from pathlib import Path

import pytest
from PyQt5.QtCore import QObject, pyqtSignal

from src.android_manager.core.adb_controller import AdbController
from src.android_manager.data import uad_loader
from src.android_manager.data.uad_loader import (
    UADLoader,
    parse_uad_entries,
    save_uad_lists,
    user_uad_path,
)
from src.android_manager.ui import apps_page as apps_ui
from src.android_manager.ui.main_window import MainWindow


def _entries(*ids):
    return [{"id": pkg, "list": "Oem", "removal": "Recommended", "description": ""} for pkg in ids]


def test_parse_uad_entries_accepts_upstream_object_format():
    data = {
        "com.example.a": {
            "list": "Oem",
            "removal": "Recommended",
            "description": "Example",
        }
    }
    entries = parse_uad_entries(data)
    assert entries == [
        {
            "id": "com.example.a",
            "list": "Oem",
            "removal": "Recommended",
            "description": "Example",
        }
    ]


def test_download_uad_lists_accepts_upstream_object(monkeypatch):
    class _Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, limit):
            return b'{"com.example.a": {"list": "Oem", "removal": "Recommended"}}'

    monkeypatch.setattr(
        uad_loader.urllib.request,
        "urlopen",
        lambda request, timeout: _Response(),
    )
    entries = uad_loader.download_uad_lists("https://example.test/uad.json")
    assert entries == [
        {"id": "com.example.a", "list": "Oem", "removal": "Recommended"}
    ]


def test_parse_uad_entries_rejects_invalid_data():
    assert parse_uad_entries(_entries("com.example.a"))[0]["id"] == "com.example.a"

    with pytest.raises(ValueError):
        parse_uad_entries({"com.example.a": "not an object"})
    with pytest.raises(ValueError):
        parse_uad_entries({})
    with pytest.raises(ValueError):
        parse_uad_entries([])
    with pytest.raises(ValueError):
        parse_uad_entries(["com.example.a"])
    with pytest.raises(ValueError):
        parse_uad_entries([{"list": "Oem"}])
    with pytest.raises(ValueError):
        parse_uad_entries([{"id": "   "}])


def test_save_uad_lists_writes_json_atomically(tmp_path):
    target = tmp_path / "nested" / "uad_lists.json"
    saved = save_uad_lists(_entries("com.example.a", "com.example.b"), target)

    assert saved == target
    assert json.loads(target.read_text(encoding="utf-8")) == _entries(
        "com.example.a", "com.example.b"
    )
    leftovers = list(target.parent.glob("uad-*.json"))
    assert leftovers == []


def test_loader_prefers_user_downloaded_file(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    target = user_uad_path()
    save_uad_lists(_entries("com.example.user"), target)

    loader = UADLoader()
    assert loader.load_lists() is True
    assert loader.source_path == target
    assert loader.get_app_info("com.example.user")["removal"] == "Recommended"


def test_update_from_source_saves_and_reloads(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    loader = UADLoader()
    loader.uad_info = {"com.example.old": {"id": "com.example.old"}}
    loader._data_loaded = True

    monkeypatch.setattr(
        uad_loader, "download_uad_lists", lambda url, timeout: _entries("com.example.new")
    )
    count = loader.update_from_source()

    assert count == 1
    assert loader.get_app_info("com.example.new") is not None
    assert loader.get_app_info("com.example.old") is None
    assert json.loads(user_uad_path().read_text(encoding="utf-8")) == _entries(
        "com.example.new"
    )


def test_update_failure_keeps_existing_data(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    target = user_uad_path()
    save_uad_lists(_entries("com.example.saved"), target)
    loader = UADLoader()
    assert loader.load_lists()

    def fail(url, timeout):
        raise ValueError("invalid JSON")

    monkeypatch.setattr(uad_loader, "download_uad_lists", fail)
    with pytest.raises(ValueError):
        loader.update_from_source()

    assert loader.get_app_info("com.example.saved") is not None
    assert json.loads(target.read_text(encoding="utf-8")) == _entries("com.example.saved")


class _FakeUpdateWorker(QObject):
    succeeded = pyqtSignal(int)
    failed = pyqtSignal(str)
    finished = pyqtSignal()

    outcome = "ok"
    instances = []

    def __init__(self, loader, parent=None):
        super().__init__(parent)
        self.loader = loader
        _FakeUpdateWorker.instances.append(self)

    def start(self):
        if _FakeUpdateWorker.outcome == "ok":
            self.succeeded.emit(42)
        else:
            self.failed.emit("network is down")
        self.finished.emit()

    def isRunning(self):
        return False

    def wait(self, timeout_ms=0):
        return True


def _apps_window(qapp, monkeypatch):
    monkeypatch.setattr(AdbController, "adb_available", staticmethod(lambda: False))
    monkeypatch.setattr(
        AdbController, "get_device_properties",
        lambda self, device, *args, **kwargs: None,
    )
    window = MainWindow()
    qapp.processEvents()
    window.devices_page._handle_devices("List of devices attached\nR58M123\tdevice\n")
    window._open_device("R58M123")
    window.apps_page.set_device("R58M123", "Test device")
    window.stack.setCurrentIndex(MainWindow.PAGE_APPS)
    qapp.processEvents()
    return window


def test_update_button_runs_worker_and_reports_success(qapp, monkeypatch):
    _FakeUpdateWorker.instances = []
    _FakeUpdateWorker.outcome = "ok"
    messages = []
    monkeypatch.setattr(apps_ui, "UADUpdateWorker", _FakeUpdateWorker)
    monkeypatch.setattr(
        apps_ui.QMessageBox, "information",
        lambda *args, **kwargs: messages.append(args),
    )
    window = _apps_window(qapp, monkeypatch)
    page = window.apps_page

    page.uad_update_btn.click()
    qapp.processEvents()

    assert _FakeUpdateWorker.instances
    assert page.uad_update_btn.isEnabled()
    assert page.uad_update_btn.text() == page.strings["btn_update_uad"]
    assert "42" in window.status_label.text()
    assert any("42" in str(parts) for parts in messages)
    window.close()


def test_update_button_reports_failure_and_restores_button(qapp, monkeypatch):
    _FakeUpdateWorker.instances = []
    _FakeUpdateWorker.outcome = "fail"
    warnings = []
    monkeypatch.setattr(apps_ui, "UADUpdateWorker", _FakeUpdateWorker)
    monkeypatch.setattr(
        apps_ui.QMessageBox, "warning",
        lambda *args, **kwargs: warnings.append(args),
    )
    window = _apps_window(qapp, monkeypatch)
    page = window.apps_page

    page.uad_update_btn.click()
    qapp.processEvents()

    assert page.uad_update_btn.isEnabled()
    assert page.uad_update_btn.text() == page.strings["btn_update_uad"]
    assert any("network is down" in str(parts) for parts in warnings)
    window.close()
