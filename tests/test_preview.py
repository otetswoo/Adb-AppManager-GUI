"""Tests for file preview helpers, preview dialog and FilesPage preview flow."""

import os
import pathlib

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QImage

from src.android_manager.core.adb_controller import AdbController
from src.android_manager.core.preview import detect_preview_kind, read_text_preview
from src.android_manager.ui.files_page import FilesPage
from src.android_manager.ui.preview_dialog import PreviewDialog
from src.android_manager.utils.i18n import get_strings


def test_detect_preview_kind():
    assert detect_preview_kind("photo.JPG") == "image"
    assert detect_preview_kind("notes.txt") == "text"
    assert detect_preview_kind("song.mp3") == "audio"
    assert detect_preview_kind("movie.mkv") == "video"
    assert detect_preview_kind("archive.zip") == "other"
    assert detect_preview_kind("noext") == "other"


def test_read_text_preview_truncates(tmp_path):
    path = tmp_path / "big.txt"
    path.write_text("abcdefghij", encoding="utf-8")
    text, truncated = read_text_preview(str(path), max_bytes=4)
    assert text == "abcd"
    assert truncated is True
    text, truncated = read_text_preview(str(path), max_bytes=100)
    assert text == "abcdefghij"
    assert truncated is False


def test_preview_dialog_text_and_other(qapp, tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("hello preview", encoding="utf-8")
    dialog = PreviewDialog(str(path), "notes.txt", get_strings("en"))
    assert dialog.kind == "text"
    assert dialog.text_edit.toPlainText() == "hello preview"
    dialog.close()

    other = tmp_path / "archive.zip"
    other.write_bytes(b"PK\x03\x04")
    dialog2 = PreviewDialog(str(other), "archive.zip", get_strings("en"))
    assert dialog2.kind == "other"
    assert dialog2.text_edit is None
    dialog2.close()


def test_preview_dialog_image(qapp, tmp_path):
    path = tmp_path / "pic.png"
    image = QImage(64, 32, QImage.Format_RGB32)
    image.fill(Qt.red)
    assert image.save(str(path))
    dialog = PreviewDialog(str(path), "pic.png", get_strings("en"))
    dialog.show()
    qapp.processEvents()
    assert dialog.kind == "image"
    assert dialog.image_label is not None
    assert not dialog.image_label.pixmap().isNull()
    dialog.close()


def test_files_page_preview_flow(qapp, monkeypatch):
    from src.android_manager.ui import files_page as fp

    adb = AdbController()
    page = FilesPage(adb, get_strings("en"))

    class FakeFiles:
        def list_dir(self, device, path, callback, error_callback=None):
            callback("-rw-rw---- 1 u0_a1 sdcard_rw 12 2026-12-25 10:05 note.txt\n")

        def pull(self, device, remote, local, callback=None, error_callback=None):
            pathlib.Path(local).write_text("hello preview", encoding="utf-8")
            callback(local)

    page.files = FakeFiles()
    opened = []

    class FakeDialog:
        def __init__(self, local_path, display_name, strings, parent=None):
            opened.append((local_path, display_name))

        def show(self):
            pass

    monkeypatch.setattr(fp, "PreviewDialog", FakeDialog)
    page.set_device("dev1", "Test device")
    page.refresh()
    page.show()
    qapp.processEvents()
    item = page.table.item(0, FilesPage.COL_NAME)
    page.table.selectRow(0)
    page._on_item_double_clicked(item)
    assert opened
    local_path, name = opened[0]
    assert name == "note.txt"
    assert os.path.exists(local_path)
    page.shutdown()
    assert not os.path.exists(local_path)
