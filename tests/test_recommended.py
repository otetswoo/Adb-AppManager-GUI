"""Tests for the Recommended apps catalog and UI."""

from pathlib import Path

import pytest
from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtWidgets import QMessageBox

from src.android_manager.core.adb_controller import AdbController
from src.android_manager.core import recommended_apps as rec
from src.android_manager.ui import recommended_page as rp
from src.android_manager.ui.main_window import MainWindow
from src.android_manager.ui.recommended_page import RecommendedPage
from src.android_manager.utils.i18n import get_strings


def test_catalog_categories_and_icons():
    phone = {app.id for app in rec.apps_for_category("phone")}
    tv = {app.id for app in rec.apps_for_category("tv")}
    assert phone == {
        "document_scanner", "mpvex", "luch", "yamusic", "localsend",
        "urlcheck", "xiaomi_scanner", "apkupdater", "nova", "stepsy",
    }
    assert tv == {"luch", "solatv", "localsend", "apkupdater"}
    for app in rec.RECOMMENDED_APPS:
        assert app.source_url.startswith("http")
        assert Path(app.icon_path).is_file()


def test_choose_apk_asset_uses_device_abi():
    mpvex = [
        {"name": "mpvEx-arm64-v8a-v1.3.1.apk"},
        {"name": "mpvEx-armeabi-v7a-v1.3.1.apk"},
        {"name": "mpvEx-universal-v1.3.1.apk"},
        {"name": "mpvEx-playstore-v1.3.1.apk"},
    ]
    assert rec.choose_apk_asset(mpvex, "arm64-v8a")["name"].startswith("mpvEx-arm64")
    assert rec.choose_apk_asset(mpvex, "armeabi-v7a")["name"].startswith("mpvEx-armeabi")

    oss = [
        {"name": "app-arm64-v8a-release.apk"},
        {"name": "app-armeabi-v7a-release.apk"},
    ]
    assert rec.choose_apk_asset(oss, "arm64-v8a")["name"] == "app-arm64-v8a-release.apk"
    assert rec.choose_apk_asset(oss, "armeabi-v7a")["name"] == "app-armeabi-v7a-release.apk"

    local = [
        {"name": "LocalSend-1.19.1-android-arm32v7.apk"},
        {"name": "LocalSend-1.19.1-android-arm64v8.apk"},
        {"name": "LocalSend-1.19.1-android-google-play.apk"},
    ]
    assert rec.choose_apk_asset(local, "arm64-v8a")["name"] == "LocalSend-1.19.1-android-arm64v8.apk"

    assert rec.choose_apk_asset(
        [{"name": "Nova_1.35.2-fdroid.apk"}, {"name": "Nova_1.35.2.apk"}], "arm64-v8a"
    )["name"] == "Nova_1.35.2.apk"

    with pytest.raises(RuntimeError):
        rec.choose_apk_asset([{"name": "yamusic-rs-arm64-v8a.apk"}], "armeabi-v7a")


def test_oss_release_scans_android_tag(monkeypatch):
    app = rec.get_app("document_scanner")
    releases = [
        {"tag_name": "com.akylas.cardwallet/ios/alpha/2.00.3/73",
         "assets": [{"name": "nsdocumentscanner.ipa", "browser_download_url": "x"}]},
        {"tag_name": "com.akylas.documentscanner/android/github/2.00.3/169",
         "assets": [{"name": "app-arm64-v8a-release.apk", "browser_download_url": "https://example/a.apk", "size": 10},
                    {"name": "app-armeabi-v7a-release.apk", "browser_download_url": "https://example/b.apk", "size": 9}]},
    ]
    monkeypatch.setattr(rec, "_api_get", lambda url: releases)
    url, name, size = rec.resolve_download(app, "arm64-v8a")
    assert url == "https://example/a.apk"
    assert name == "app-arm64-v8a-release.apk"
    assert size == 10


def test_direct_download_for_solatv():
    url, name, size = rec.resolve_download(rec.get_app("solatv"), "arm64-v8a")
    assert url == "https://solatv.ru/dl.php?place=install"
    assert name == "solatv.apk"
    assert size == 0


class _FakeWorker(QObject):
    stage = pyqtSignal(str)
    progress = pyqtSignal(int, int)
    succeeded = pyqtSignal(str)
    failed = pyqtSignal(str)
    finished = pyqtSignal()
    instances = []

    def __init__(self, app, serial, parent=None):
        super().__init__(parent)
        self.app = app
        self.serial = serial
        self.started = False
        _FakeWorker.instances.append(self)

    def start(self):
        self.started = True

    def isRunning(self):
        return False

    def wait(self, timeout_ms=0):
        return True


def test_recommended_page_categories_and_install(qapp, monkeypatch):
    _FakeWorker.instances = []
    info_messages = []
    warning_messages = []
    monkeypatch.setattr(rp, "RecommendedInstallWorker", _FakeWorker)
    monkeypatch.setattr(rp.QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    monkeypatch.setattr(rp.QMessageBox, "information", lambda *a, **k: info_messages.append(a))
    monkeypatch.setattr(rp.QMessageBox, "warning", lambda *a, **k: warning_messages.append(a))
    page = RecommendedPage(AdbController(), get_strings("en"))
    page.set_language("en")
    page.set_device("dev-1", "Pixel")
    try:
        assert len(page._buttons) == 10
        page.tv_btn.click()
        qapp.processEvents()
        assert len(page._buttons) == 4
        assert set(page._buttons) == {"luch", "solatv", "localsend", "apkupdater"}
        page.phone_btn.click()
        qapp.processEvents()
        assert len(page._buttons) == 10

        statuses = []
        page.status.connect(statuses.append)
        assert not hasattr(page, "status_label")
        assert page.progress_bar.isTextVisible() is False

        page._on_app_clicked(rec.get_app("urlcheck"))
        worker = _FakeWorker.instances[-1]
        assert worker.started is True
        assert worker.serial == "dev-1"
        worker.stage.emit("download")
        assert "Downloading" in statuses[-1]
        worker.progress.emit(50, 100)
        assert "50%" in statuses[-1]
        worker.succeeded.emit("URLCheck-3.5.apk")
        assert "Installed" in statuses[-1]
        assert info_messages
        worker.finished.emit()
        assert page._worker is None
        assert all(btn.isEnabled() for btn in page._buttons.values())

        page._on_app_clicked(rec.get_app("stepsy"))
        worker2 = _FakeWorker.instances[-1]
        worker2.failed.emit("network error")
        assert "Failed to install" in statuses[-1]
        assert warning_messages
        worker2.finished.emit()
        assert page._worker is None
    finally:
        page.close()


def test_apps_page_has_recommended_tab(qapp, monkeypatch):
    monkeypatch.setattr(AdbController, "adb_available", staticmethod(lambda: False))
    monkeypatch.setattr(AdbController, "get_device_properties",
                        lambda self, device, *args, **kwargs: None)
    window = MainWindow()
    qapp.processEvents()
    try:
        page = window.apps_page
        assert page.content_stack.currentIndex() == 0
        page.recommended_tab.click()
        qapp.processEvents()
        assert page.content_stack.currentIndex() == 1
        assert page.content_stack.currentWidget() is page.recommended_page
        page.installed_tab.click()
        qapp.processEvents()
        assert page.content_stack.currentIndex() == 0
    finally:
        window.close()
