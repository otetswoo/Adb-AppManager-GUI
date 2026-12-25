"""Tests for the package-list batch input dialog and parse helper."""

from PyQt5.QtWidgets import QDialog

from src.android_manager.core.adb_controller import PackageInfo
from src.android_manager.ui.batch_dialog import BatchInputDialog, parse_package_list
from src.android_manager.utils.constants import STATUS_ENABLED, TYPE_SYSTEM, TYPE_USER
from src.android_manager.utils.i18n import get_strings


def _packages():
    return [
        PackageInfo("com.example.one", STATUS_ENABLED, TYPE_USER, "/data/app/one/base.apk", "One"),
        PackageInfo("com.android.chrome", STATUS_ENABLED, TYPE_SYSTEM, "/system/app/Chrome.apk", "Chrome"),
    ]


def test_parse_package_list():
    text = "com.example.one\ncom.example.two, com.example.one; com.android.chrome\n123bad"
    assert parse_package_list(text) == [
        "com.example.one",
        "com.example.two",
        "com.android.chrome",
    ]
    assert parse_package_list("") == []
    assert parse_package_list("123bad com.example.ok") == ["com.example.ok"]


def test_batch_dialog_matches_and_enables_buttons(qapp):
    strings = get_strings("en")
    dialog = BatchInputDialog(_packages(), strings)
    assert not dialog.mark_btn.isEnabled()

    dialog.editor.setPlainText("com.example.one\ncom.example.missing\ncom.android.chrome")
    qapp.processEvents()
    assert dialog.matched == ["com.example.one", "com.android.chrome"]
    assert "2" in dialog.summary_label.text()
    assert "1" in dialog.summary_label.text()
    assert "com.example.missing" in dialog.unknown_label.text()
    assert dialog.mark_btn.isEnabled()
    assert dialog.disable_btn.isEnabled()
    assert dialog.uninstall_btn.isEnabled()

    dialog._accept("disable")
    assert dialog.result() == QDialog.Accepted
    assert dialog.action == "disable"
    assert dialog.matched == ["com.example.one", "com.android.chrome"]


def test_batch_dialog_no_match(qapp):
    strings = get_strings("ru")
    dialog = BatchInputDialog(_packages(), strings)
    dialog.editor.setPlainText("com.unknown.app")
    qapp.processEvents()
    assert dialog.matched == []
    assert not dialog.mark_btn.isEnabled()
    dialog._accept("mark")
    assert dialog.result() != QDialog.Accepted
    assert dialog.action == ""
