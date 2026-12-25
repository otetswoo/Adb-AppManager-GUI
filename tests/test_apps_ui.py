"""Tests for the redesigned apps table: columns, icons data, search and batch marking."""

from src.android_manager.core.adb_controller import AdbController, PackageInfo
from src.android_manager.ui.adwaita import AdwaitaComboBox
from src.android_manager.ui.main_window import MainWindow
from src.android_manager.ui.package_table import STATE_ROLE
from src.android_manager.utils.constants import (
    STATUS_DISABLED,
    STATUS_ENABLED,
    THEME_DARK,
    TYPE_SYSTEM,
    TYPE_USER,
)
from src.android_manager.utils.i18n import get_strings


def _demo_packages():
    return [
        PackageInfo(
            "com.example.demo", STATUS_ENABLED, TYPE_USER,
            "/data/app/com.example.demo/base.apk", "Demo App",
        ),
        PackageInfo(
            "com.android.chrome", STATUS_ENABLED, TYPE_SYSTEM,
            "/system/product/app/Chrome/Chrome.apk", "Chrome",
        ),
        PackageInfo(
            "com.example.disabled", STATUS_DISABLED, TYPE_USER,
            "/data/app/com.example.disabled/base.apk", "",
        ),
    ]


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
    page.all_packages = _demo_packages()
    page._apply_filters()
    window.stack.setCurrentIndex(MainWindow.PAGE_APPS)
    qapp.processEvents()
    return window


def test_table_columns_labels_and_icon_data(qapp, monkeypatch):
    window = _apps_window(qapp, monkeypatch)
    table = window.apps_page.package_table

    assert table.columnCount() == 5
    strings = get_strings(window.current_lang)
    headers = [table.horizontalHeaderItem(i).text() for i in range(5)]
    assert headers[1] == strings["col_app"]
    assert headers[2] == strings["col_package"]

    names = [table.item(row, table.COL_NAME).text() for row in range(table.rowCount())]
    assert "Demo App" in names
    assert "Chrome" in names
    # Missing label falls back to a friendly package-derived name.
    assert "Disabled" in names

    row = next(
        r for r in range(table.rowCount())
        if table.item(r, table.COL_PACKAGE).text() == "com.example.demo"
    )
    assert table.item(row, table.COL_PACKAGE).text() == "com.example.demo"
    status_item = table.item(row, table.COL_STATUS)
    type_item = table.item(row, table.COL_TYPE)
    assert status_item.text() == ""
    assert type_item.text() == ""
    assert status_item.data(STATE_ROLE) == "enabled"
    assert type_item.data(STATE_ROLE) == "user"
    assert status_item.toolTip() == strings["stat_en"]
    assert type_item.toolTip() == strings["type_user"]

    disabled_row = next(
        r for r in range(table.rowCount())
        if table.item(r, table.COL_PACKAGE).text() == "com.example.disabled"
    )
    assert table.item(disabled_row, table.COL_STATUS).data(STATE_ROLE) == "disabled"
    window.close()


def test_search_matches_app_name_and_package(qapp, monkeypatch):
    window = _apps_window(qapp, monkeypatch)
    page = window.apps_page
    table = page.package_table

    page.filter_bar.search_input.setText("demo app")
    page._apply_filters()
    qapp.processEvents()
    assert table.rowCount() == 1
    assert table.item(0, table.COL_PACKAGE).text() == "com.example.demo"

    page.filter_bar.search_input.setText("chrome")
    page._apply_filters()
    qapp.processEvents()
    assert table.rowCount() == 1
    assert table.item(0, table.COL_PACKAGE).text() == "com.android.chrome"

    page.filter_bar.search_input.setText("")
    page._apply_filters()
    qapp.processEvents()
    assert table.rowCount() == 3
    window.close()


def test_update_label_in_place(qapp, monkeypatch):
    window = _apps_window(qapp, monkeypatch)
    table = window.apps_page.package_table
    table.update_label("com.example.disabled", "Resolved Name")
    row = next(
        r for r in range(table.rowCount())
        if table.item(r, table.COL_PACKAGE).text() == "com.example.disabled"
    )
    assert table.item(row, table.COL_NAME).text() == "Resolved Name"
    window.close()


def test_check_packages_hidden_by_filter_survives(qapp, monkeypatch):
    window = _apps_window(qapp, monkeypatch)
    page = window.apps_page
    table = page.package_table

    page.filter_bar.search_input.setText("chrome")
    page._apply_filters()
    qapp.processEvents()
    assert table.rowCount() == 1

    matched = table.check_packages(["com.example.demo", "com.unknown.pkg"])
    assert matched == ["com.example.demo"]
    # The hidden package stays selected and counted.
    assert table.checked_packages() == ["com.example.demo"]
    assert page.selected_label.text().endswith("1")

    page.filter_bar.search_input.setText("")
    page._apply_filters()
    qapp.processEvents()
    row = next(
        r for r in range(table.rowCount())
        if table.item(r, table.COL_PACKAGE).text() == "com.example.demo"
    )
    assert table.item(row, table.COL_CHECK).checkState() == 2  # Qt.Checked
    window.close()


def test_adwaita_combobox_basic(qapp):
    combo = AdwaitaComboBox()
    combo.addItems(["One", "Two"])
    combo.setCurrentIndex(1)
    assert combo.currentText() == "Two"
    assert combo.sizeHint().height() == 36
    assert combo.sizeHint().width() >= 110
    combo.show()
    qapp.processEvents()
    combo.grab()  # exercises the custom paintEvent
    combo.close()


def test_prefer_x11_for_embedding(monkeypatch):
    from src.android_manager import main as app_main

    monkeypatch.delenv("QT_QPA_PLATFORM", raising=False)
    monkeypatch.delenv("ADB_APP_NATIVE_WAYLAND", raising=False)
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.setenv("DISPLAY", ":0")
    app_main._prefer_x11_for_embedding()
    import os
    assert os.environ.get("QT_QPA_PLATFORM") == "xcb"

    monkeypatch.setenv("QT_QPA_PLATFORM", "wayland")
    app_main._prefer_x11_for_embedding()
    assert os.environ.get("QT_QPA_PLATFORM") == "xcb"

    monkeypatch.setenv("QT_QPA_PLATFORM", "wayland")
    monkeypatch.setenv("ADB_APP_NATIVE_WAYLAND", "1")
    app_main._prefer_x11_for_embedding()
    assert os.environ.get("QT_QPA_PLATFORM") == "wayland"

    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.delenv("ADB_APP_NATIVE_WAYLAND", raising=False)
    app_main._prefer_x11_for_embedding()
    assert os.environ.get("QT_QPA_PLATFORM") == "offscreen"


def test_find_scrcpy_window_missing_title():
    from src.android_manager.core.scrcpy_controller import find_scrcpy_window

    assert find_scrcpy_window("definitely-no-such-scrcpy-window-xyz", 0) == 0
