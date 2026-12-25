"""Offscreen UI smoke tests for the page-navigation interface."""

from src.android_manager.core.adb_controller import AdbController, PackageInfo
from src.android_manager.ui.files_page import FilesPage
from src.android_manager.ui.main_window import MainWindow
from src.android_manager.utils.constants import (
    STATUS_DISABLED,
    STATUS_ENABLED,
    TYPE_SYSTEM,
    TYPE_USER,
)
from src.android_manager.utils.i18n import get_strings


def _demo_packages():
    return [
        PackageInfo(
            "com.example.demo",
            STATUS_ENABLED,
            TYPE_USER,
            "/data/app/~~abc/com.example.demo/base.apk",
        ),
        PackageInfo(
            "com.android.chrome",
            STATUS_ENABLED,
            TYPE_SYSTEM,
            "/system/product/app/Chrome/Chrome.apk",
        ),
        PackageInfo(
            "com.example.disabled",
            STATUS_DISABLED,
            TYPE_USER,
            "/data/app/com.example.disabled/base.apk",
        ),
    ]


def _make_window(qapp, monkeypatch):
    monkeypatch.setattr(AdbController, "adb_available", staticmethod(lambda: False))
    monkeypatch.setattr(
        AdbController, "get_device_properties",
        lambda self, device, *args, **kwargs: None,
    )
    window = MainWindow()
    qapp.processEvents()
    return window


def _make_apps_window(qapp, monkeypatch):
    window = _make_window(qapp, monkeypatch)
    window.devices_page._handle_devices(
        "List of devices attached\nR58M123\tdevice\n"
    )
    window._open_device("R58M123")
    page = window.apps_page
    page.set_device("R58M123", "Samsung Galaxy A52 · Android 14")
    page.all_packages = _demo_packages()
    page._apply_filters()
    window.stack.setCurrentIndex(MainWindow.PAGE_APPS)
    qapp.processEvents()
    return window


def test_home_shows_device_cards(qapp, monkeypatch):
    window = _make_window(qapp, monkeypatch)
    page = window.devices_page
    assert not page.empty_frame.isHidden()

    page._handle_devices(
        "List of devices attached\n"
        "R58M123\tdevice\n"
        "192.168.1.50:5555\tdevice\n"
    )
    qapp.processEvents()
    assert set(page.cards) == {"R58M123", "192.168.1.50:5555"}
    assert page.empty_frame.isHidden()
    strings = get_strings(window.current_lang)
    assert page.cards["R58M123"].badge_label.text() == strings["badge_usb"]
    assert page.cards["192.168.1.50:5555"].badge_label.text() == strings["badge_wifi"]

    page._handle_props(
        "R58M123",
        "[ro.product.brand]: [Samsung]\n"
        "[ro.product.model]: [Galaxy A52]\n"
        "[ro.build.version.release]: [14]\n",
    )
    assert "Samsung Galaxy A52" in page.get_info("R58M123")
    assert "Android 14" in page.get_info("R58M123")

    opened = []
    page.device_opened.connect(opened.append)
    page.cards["R58M123"].clicked.emit("R58M123")
    assert opened == ["R58M123"]
    window.close()


def test_navigation_device_hub_and_modes(qapp, monkeypatch):
    window = _make_window(qapp, monkeypatch)
    monkeypatch.setattr(window.apps_page, "load_packages", lambda: None)
    monkeypatch.setattr(window.files_page, "refresh", lambda: None)
    window.devices_page._handle_devices(
        "List of devices attached\nR58M123\tdevice\n"
    )
    window.devices_page._handle_props(
        "R58M123",
        "[ro.product.brand]: [Samsung]\n"
        "[ro.product.model]: [Galaxy A52]\n"
        "[ro.build.version.release]: [14]\n",
    )

    window._open_device("R58M123")
    assert window.stack.currentIndex() == MainWindow.PAGE_DEVICE
    assert "Galaxy A52" in window.device_page.title_label.text()
    assert window.device_page.serial == "R58M123"
    assert set(window.device_page.cards) == {"apps", "files"}
    assert window.device_page.mirror_panel.device == "R58M123"

    window.device_page.mode_selected.emit("apps")
    assert window.stack.currentIndex() == MainWindow.PAGE_APPS
    assert window.apps_page.device == "R58M123"

    window.apps_page.back_requested.emit()
    assert window.stack.currentIndex() == MainWindow.PAGE_DEVICE

    window.device_page.mode_selected.emit("files")
    assert window.stack.currentIndex() == MainWindow.PAGE_FILES
    assert window.files_page.device == "R58M123"

    window.files_page.back_requested.emit()
    assert window.stack.currentIndex() == MainWindow.PAGE_DEVICE

    window.device_page.back_requested.emit()
    assert window.stack.currentIndex() == MainWindow.PAGE_DEVICES
    window.close()


def test_package_table_multi_select(qapp, monkeypatch):
    window = _make_apps_window(qapp, monkeypatch)
    page = window.apps_page
    table = page.package_table

    assert table.rowCount() == 3
    assert table.checked_packages() == []

    table.select_all_visible()
    assert table.checked_packages() == [
        "com.android.chrome",
        "com.example.demo",
        "com.example.disabled",
    ]
    assert page.selected_label.text().endswith("3")
    assert page.uninstall_btn.isEnabled()
    assert page.uninstall_btn.text().endswith("(3)")

    table.clear_selection()
    item = table.item(0, table.COL_CHECK)
    item.setCheckState(2)  # Qt.Checked
    assert table.checked_packages() == ["com.example.demo"]
    window.close()


def test_filters_update_visible_rows(qapp, monkeypatch):
    window = _make_apps_window(qapp, monkeypatch)
    page = window.apps_page
    table = page.package_table
    page.filter_bar.type_filter.setCurrentIndex(
        page.filter_bar.type_filter.findData(TYPE_SYSTEM)
    )
    qapp.processEvents()
    assert table.rowCount() == 1
    assert table.item(0, table.COL_PACKAGE).text() == "com.android.chrome"

    page.filter_bar.type_filter.setCurrentIndex(0)
    page.filter_bar.status_filter.setCurrentIndex(
        page.filter_bar.status_filter.findData(STATUS_DISABLED)
    )
    qapp.processEvents()
    assert table.rowCount() == 1
    assert table.item(0, table.COL_PACKAGE).text() == "com.example.disabled"
    window.close()


def test_language_switch_updates_all_pages(qapp, monkeypatch):
    window = _make_apps_window(qapp, monkeypatch)
    window.lang_combo.setCurrentIndex(window.lang_combo.findData("ru"))
    qapp.processEvents()
    assert window.current_lang == "ru"
    assert window.apps_page.disable_btn.text().startswith("Отключить")
    assert "Выбрано" in window.apps_page.selected_label.text()
    assert window.devices_page.title_label.text() == "Устройства"
    assert window.files_page.title_label.text() == "Файлы"

    window.lang_combo.setCurrentIndex(window.lang_combo.findData("en"))
    qapp.processEvents()
    assert window.current_lang == "en"
    assert window.apps_page.disable_btn.text().startswith("Disable")
    assert "Selected" in window.apps_page.selected_label.text()
    assert window.devices_page.title_label.text() == "Devices"
    window.close()


def test_info_panel_shows_selected_package(qapp, monkeypatch):
    window = _make_apps_window(qapp, monkeypatch)
    window.show()
    qapp.processEvents()
    window.apps_page.package_table.selectRow(0)
    qapp.processEvents()
    assert window.apps_page.info_panel.scroll_area.isVisible()
    assert window.apps_page.info_panel.title_label.text() == "com.example.demo"
    window.close()


def test_files_page_listing_and_navigation(qapp):
    adb = AdbController()
    page = FilesPage(adb, get_strings("en"))
    calls = []

    class FakeFiles:
        def list_dir(self, device, path, callback, error_callback=None):
            calls.append((device, path))
            if path == "/sdcard":
                callback(
                    "total 0\n"
                    "drwxrwx--x 2 root sdcard_rw 4096 2026-12-25 10:00 Download\n"
                    "-rw-rw---- 1 u0_a1 sdcard_rw 2048 2026-12-25 10:05 note.txt\n"
                )
            else:
                callback("")

    page.files = FakeFiles()
    page.set_device("dev1", "Test Device")
    page.refresh()
    page.show()
    qapp.processEvents()

    assert page.path == "/sdcard"
    assert page.table.rowCount() == 2
    assert calls[-1] == ("dev1", "/sdcard")
    assert page.table.item(0, FilesPage.COL_NAME).text() == "Download/"
    assert page.table.item(1, FilesPage.COL_NAME).text() == "note.txt"

    page._on_item_double_clicked(page.table.item(0, FilesPage.COL_NAME))
    assert page.path == "/sdcard/Download"
    assert calls[-1] == ("dev1", "/sdcard/Download")

    page._go_up()
    assert page.path == "/sdcard"
    page.close()


