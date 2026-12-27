"""Tests for exporting the installed package list for external analysis."""

import csv
import io
import json

from src.android_manager.core.adb_controller import AdbController, PackageInfo
from src.android_manager.core.app_export import (
    build_export_payload,
    export_package_list,
    render_csv,
    render_json,
    render_markdown,
)
from src.android_manager.ui import apps_page as apps_ui
from src.android_manager.ui.main_window import MainWindow
from src.android_manager.utils.constants import (
    STATUS_DISABLED,
    STATUS_ENABLED,
    TYPE_SYSTEM,
    TYPE_USER,
)


class _FakeUad:
    def __init__(self, data):
        self.data = data

    def get_app_info(self, package):
        return self.data.get(package)


def _packages():
    return [
        PackageInfo(
            "com.example.demo", STATUS_ENABLED, TYPE_USER,
            "/data/app/com.example.demo/base.apk", "Demo App",
        ),
        PackageInfo(
            "com.android.chrome", STATUS_DISABLED, TYPE_SYSTEM,
            "/system/product/app/Chrome/Chrome.apk", "Chrome",
        ),
    ]


def _uad():
    return _FakeUad(
        {
            "com.android.chrome": {
                "id": "com.android.chrome",
                "list": "Oem",
                "removal": "Recommended",
                "description": "Chrome description\nsecond line",
            }
        }
    )


def test_build_export_payload_and_json():
    payload = build_export_payload(
        _packages(),
        uad_loader=_uad(),
        serial="R58M123",
        device_info="Samsung Galaxy A52 · Android 14",
        exported_at="2026-12-27T12:00:00+03:00",
    )
    assert payload["schema"] == "android-app-manager.packages/1"
    assert payload["device"]["serial"] == "R58M123"
    assert payload["summary"] == {
        "total": 2,
        "system": 1,
        "user": 1,
        "enabled": 1,
        "disabled": 1,
        "with_uad": 1,
    }
    chrome = payload["packages"][1]
    assert chrome["package"] == "com.android.chrome"
    assert chrome["uad"]["removal"] == "Recommended"
    assert "uad" not in payload["packages"][0]

    restored = json.loads(render_json(payload))
    assert restored["packages"][0]["label"] == "Demo App"


def test_render_csv_and_markdown():
    payload = build_export_payload(
        _packages(),
        uad_loader=_uad(),
        serial="R58M123",
        device_info="Test device",
        exported_at="2026-12-27T12:00:00+03:00",
    )
    rows = list(csv.reader(io.StringIO(render_csv(payload))))
    assert rows[0][0] == "package"
    assert rows[1][0] == "com.example.demo"
    assert rows[2][5:8] == ["Oem", "Recommended", "Chrome description\nsecond line"]

    markdown = render_markdown(payload)
    assert "# Список приложений Android" in markdown
    assert "| Пакет | Название |" in markdown
    assert "`com.android.chrome` — Chrome" in markdown
    assert "Chrome description\nsecond line" in markdown
    assert "R58M123" in markdown


def test_export_package_list_uses_extension(tmp_path):
    md = export_package_list(
        str(tmp_path / "apps.md"), _packages(), uad_loader=_uad(),
        serial="R58M123", device_info="Test device",
        exported_at="2026-12-27T12:00:00+03:00",
    )
    assert md.is_file()
    assert "# Список приложений Android" in md.read_text(encoding="utf-8")

    json_path = export_package_list(
        str(tmp_path / "apps.json"), _packages(), uad_loader=_uad(),
        serial="R58M123", device_info="Test device",
        exported_at="2026-12-27T12:00:00+03:00",
    )
    assert json.loads(json_path.read_text(encoding="utf-8"))["summary"]["total"] == 2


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
    page = window.apps_page
    page.set_device("R58M123", "Test device")
    page.all_packages = _packages()
    page.uad_loader.uad_info = {
        "com.android.chrome": {
            "id": "com.android.chrome",
            "list": "Oem",
            "removal": "Recommended",
            "description": "Chrome description",
        }
    }
    page.uad_loader._data_loaded = True
    page._apply_filters()
    window.stack.setCurrentIndex(MainWindow.PAGE_APPS)
    qapp.processEvents()
    return window


def test_export_list_button_saves_file(qapp, monkeypatch, tmp_path):
    target = tmp_path / "export.json"
    messages = []
    monkeypatch.setattr(
        apps_ui.QFileDialog, "getSaveFileName",
        lambda *args, **kwargs: (str(target), "JSON (*.json)"),
    )
    monkeypatch.setattr(
        apps_ui.QMessageBox, "information",
        lambda *args, **kwargs: messages.append(args),
    )
    window = _apps_window(qapp, monkeypatch)
    try:
        page = window.apps_page
        page.export_list_btn.click()
        qapp.processEvents()
        assert target.is_file()
        data = json.loads(target.read_text(encoding="utf-8"))
        assert data["summary"]["total"] == 2
        assert messages
        assert str(target) in window.status_label.text()
    finally:
        window.close()


def test_export_list_button_without_packages(qapp, monkeypatch):
    messages = []
    monkeypatch.setattr(
        apps_ui.QMessageBox, "information",
        lambda *args, **kwargs: messages.append(args),
    )
    window = _apps_window(qapp, monkeypatch)
    try:
        page = window.apps_page
        page.all_packages = []
        page.export_list_btn.click()
        assert not messages
        assert page.strings["export_list_empty"] in window.status_label.text()
    finally:
        window.close()
