"""Files page: browse and manage device files over ADB."""

import os
import shutil
import tempfile
from typing import List

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.adb_controller import AdbController
from ..core.file_controller import (
    REMOTE_ROOTS,
    FileController,
    FileEntry,
    format_size,
    is_valid_name,
    join_path,
    parent_path,
    parse_ls_output,
)
from ..utils.constants import THEME_DARK
from ..utils.themes import THEMES
from .adwaita import AdwaitaComboBox
from .preview_dialog import PreviewDialog


class FilesPage(QWidget):
    """File browser for one device: download, upload, folders, delete."""

    back_requested = pyqtSignal()
    status = pyqtSignal(str)
    busy = pyqtSignal(bool)

    COL_NAME = 0
    COL_KIND = 1
    COL_SIZE = 2
    COL_MODIFIED = 3

    def __init__(
        self,
        adb: AdbController,
        strings: dict,
        file_controller: FileController = None,
        parent=None,
    ):
        super().__init__(parent)
        self.adb = adb
        self.files = file_controller or FileController(adb)
        self.strings = strings
        self.device = ""
        self._device_info = ""
        self._path = "/sdcard"
        self._last_paths = {}
        self._entries: List[FileEntry] = []
        self._busy = False
        self._request_seq = 0
        self._batch_worker = None
        self._batch_total = 0
        self._batch_failures: List[tuple] = []
        self._syncing_roots = False
        self._preview_root = None
        self._preview_seq = 0
        self._preview_dialog = None
        self._theme = THEMES[THEME_DARK]
        self._build_ui()

    # -- UI ---------------------------------------------------------------
    def _build_ui(self) -> None:
        s = self.strings
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        self.header_bar = QFrame()
        self.header_bar.setObjectName("pageHeader")
        header = QHBoxLayout(self.header_bar)
        header.setContentsMargins(12, 8, 12, 8)
        header.setSpacing(10)
        self.back_btn = QPushButton(s["btn_back_device"])
        self.back_btn.setObjectName("ghostButton")
        self.back_btn.clicked.connect(self.back_requested.emit)
        header.addWidget(self.back_btn)
        self.title_label = QLabel(s["files_page_title"])
        self.title_label.setObjectName("pageTitle")
        header.addWidget(self.title_label)
        self.device_label = QLabel("")
        self.device_label.setObjectName("dimLabel")
        header.addWidget(self.device_label)
        header.addStretch(1)
        root.addWidget(self.header_bar)

        self.path_bar = QFrame()
        self.path_bar.setObjectName("pathBar")
        path_row = QHBoxLayout(self.path_bar)
        path_row.setContentsMargins(12, 8, 12, 8)
        path_row.setSpacing(8)
        self.up_btn = QPushButton(s["btn_up"])
        self.up_btn.clicked.connect(self._go_up)
        path_row.addWidget(self.up_btn)
        self.roots_combo = AdwaitaComboBox()
        self.roots_combo.setMinimumWidth(150)
        for path in REMOTE_ROOTS:
            self.roots_combo.addItem(path, path)
        self.roots_combo.currentIndexChanged.connect(self._on_root_selected)
        path_row.addWidget(self.roots_combo)
        self.path_label = QLabel("/sdcard")
        self.path_label.setObjectName("mono")
        self.path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        path_row.addWidget(self.path_label, 1)
        self.refresh_btn = QPushButton(s["btn_refresh"])
        self.refresh_btn.clicked.connect(self.refresh)
        path_row.addWidget(self.refresh_btn)
        root.addWidget(self.path_bar)

        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.horizontalHeader().setHighlightSections(False)
        self.table.horizontalHeader().setSectionResizeMode(
            self.COL_NAME, QHeaderView.Stretch
        )
        self.table.horizontalHeader().setSectionResizeMode(
            self.COL_KIND, QHeaderView.Fixed
        )
        self.table.horizontalHeader().setSectionResizeMode(
            self.COL_SIZE, QHeaderView.Fixed
        )
        self.table.horizontalHeader().setSectionResizeMode(
            self.COL_MODIFIED, QHeaderView.Fixed
        )
        self.table.setColumnWidth(self.COL_KIND, 100)
        self.table.setColumnWidth(self.COL_SIZE, 100)
        self.table.setColumnWidth(self.COL_MODIFIED, 150)
        self.table.setHorizontalHeaderLabels(
            [
                s["col_name"],
                s["col_kind"],
                s["col_size"],
                s["col_modified"],
            ]
        )
        self.table.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        root.addWidget(self.table, 1)

        self.action_bar = QFrame()
        self.action_bar.setObjectName("actionBar")
        actions = QHBoxLayout(self.action_bar)
        actions.setContentsMargins(14, 10, 14, 10)
        actions.setSpacing(8)
        self.preview_btn = QPushButton(s["btn_preview"])
        self.preview_btn.clicked.connect(self._preview)
        actions.addWidget(self.preview_btn)
        self.pull_btn = QPushButton(s["btn_pull"])
        self.pull_btn.clicked.connect(self._pull)
        actions.addWidget(self.pull_btn)
        self.push_btn = QPushButton(s["btn_push"])
        self.push_btn.clicked.connect(self._push)
        actions.addWidget(self.push_btn)
        self.mkdir_btn = QPushButton(s["btn_mkdir"])
        self.mkdir_btn.clicked.connect(self._mkdir)
        actions.addWidget(self.mkdir_btn)
        self.rename_btn = QPushButton(s["btn_rename"])
        self.rename_btn.clicked.connect(self._rename)
        actions.addWidget(self.rename_btn)
        actions.addStretch(1)
        self.delete_btn = QPushButton(s["btn_delete"])
        self.delete_btn.setObjectName("dangerButton")
        self.delete_btn.clicked.connect(self._delete)
        actions.addWidget(self.delete_btn)
        root.addWidget(self.action_bar)

        self._update_buttons()

    # -- device / localization / theme ------------------------------------
    @property
    def path(self) -> str:
        return self._path

    def set_device(self, serial: str, info: str) -> None:
        self.device = serial
        self._device_info = info
        self.device_label.setText(info or serial)
        self._entries = []
        self.table.setRowCount(0)
        self._path = self._last_paths.get(serial, "/sdcard")
        self.path_label.setText(self._path)
        self._sync_root_combo()
        self._update_buttons()

    def update_language(self, strings: dict) -> None:
        self.strings = strings
        self.back_btn.setText(strings["btn_back_device"])
        self.title_label.setText(strings["files_page_title"])
        self.up_btn.setText(strings["btn_up"])
        self.refresh_btn.setText(strings["btn_refresh"])
        self.preview_btn.setText(strings["btn_preview"])
        self.pull_btn.setText(strings["btn_pull"])
        self.push_btn.setText(strings["btn_push"])
        self.mkdir_btn.setText(strings["btn_mkdir"])
        self.rename_btn.setText(strings["btn_rename"])
        self.delete_btn.setText(strings["btn_delete"])
        self.table.setHorizontalHeaderLabels(
            [
                strings["col_name"],
                strings["col_kind"],
                strings["col_size"],
                strings["col_modified"],
            ]
        )
        if self._entries:
            self._populate()

    def update_theme(self, theme: dict) -> None:
        self._theme = theme
        if self._entries:
            self._populate()

    # -- navigation -------------------------------------------------------
    def refresh(self) -> None:
        if not self.device:
            return
        self.open_dir(self._path)

    def open_dir(self, path: str) -> None:
        if not self.device:
            return
        self._path = path or "/"
        self._last_paths[self.device] = self._path
        self.path_label.setText(self._path)
        self._sync_root_combo()
        self._set_busy(True)
        self.status.emit(self.strings["files_loading"])
        self._request_seq += 1
        seq = self._request_seq
        self.files.list_dir(
            self.device,
            self._path,
            callback=lambda out: self._handle_listing(seq, out),
            error_callback=lambda err: self._handle_listing_error(seq, err),
        )

    def _handle_listing(self, seq: int, output: str) -> None:
        if seq != self._request_seq:
            return
        self._entries = parse_ls_output(output, self._path)
        self._populate()
        self._set_busy(False)
        if self._entries:
            self.status.emit(self.strings["files_loaded"].format(len(self._entries)))
        else:
            self.status.emit(self.strings["files_empty"])

    def _handle_listing_error(self, seq: int, message: str) -> None:
        if seq != self._request_seq:
            return
        self._set_busy(False)
        self.status.emit(self.strings["err_cmd"].format(message))

    def _go_up(self) -> None:
        self.open_dir(parent_path(self._path))

    def _sync_root_combo(self) -> None:
        best_index = -1
        best_len = -1
        for index in range(self.roots_combo.count()):
            root = self.roots_combo.itemData(index) or ""
            if (
                self._path == root
                or (root != "/" and self._path.startswith(root.rstrip("/") + "/"))
                or root == "/"
            ):
                if len(root) > best_len:
                    best_index, best_len = index, len(root)
        self._syncing_roots = True
        self.roots_combo.setCurrentIndex(best_index if best_index >= 0 else 0)
        self._syncing_roots = False

    def _on_root_selected(self, index: int) -> None:
        if self._syncing_roots or index < 0:
            return
        path = self.roots_combo.itemData(index)
        if path and path != self._path:
            self.open_dir(path)

    def _populate(self) -> None:
        s = self.strings
        theme = self._theme
        self.table.setRowCount(len(self._entries))
        for row, entry in enumerate(self._entries):
            name_item = QTableWidgetItem(entry.name + ("/" if entry.is_dir else ""))
            name_item.setData(Qt.UserRole, entry)
            name_item.setForeground(
                QColor(theme["accent"] if entry.is_dir else theme["text"])
            )
            kind_item = QTableWidgetItem(
                s["kind_dir"] if entry.is_dir else s["kind_file"]
            )
            size_item = QTableWidgetItem(
                "—" if entry.is_dir else format_size(entry.size)
            )
            modified_item = QTableWidgetItem(entry.modified)
            for item in (kind_item, size_item, modified_item):
                item.setForeground(QColor(theme["text_dim"]))
            self.table.setItem(row, self.COL_NAME, name_item)
            self.table.setItem(row, self.COL_KIND, kind_item)
            self.table.setItem(row, self.COL_SIZE, size_item)
            self.table.setItem(row, self.COL_MODIFIED, modified_item)
        self._update_buttons()

    def selected_entries(self) -> List[FileEntry]:
        rows = sorted(
            {index.row() for index in self.table.selectionModel().selectedRows()}
        )
        result = []
        for row in rows:
            item = self.table.item(row, self.COL_NAME)
            if item is None:
                continue
            entry = item.data(Qt.UserRole)
            if isinstance(entry, FileEntry):
                result.append(entry)
        return result

    def _on_item_double_clicked(self, item: QTableWidgetItem) -> None:
        entry = item.data(Qt.UserRole)
        if not isinstance(entry, FileEntry):
            return
        if entry.is_dir:
            self.open_dir(entry.path)
        else:
            self._preview_entry(entry)

    # -- state ------------------------------------------------------------
    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.busy.emit(busy)
        self._update_buttons()

    def _update_buttons(self) -> None:
        idle = not self._busy
        has_dev = bool(self.device)
        selected = self.selected_entries() if hasattr(self, "table") else []
        self.up_btn.setEnabled(idle and has_dev)
        self.refresh_btn.setEnabled(idle and has_dev)
        self.roots_combo.setEnabled(idle and has_dev)
        self.push_btn.setEnabled(idle and has_dev)
        self.mkdir_btn.setEnabled(idle and has_dev)
        self.preview_btn.setEnabled(idle and has_dev and len(selected) == 1)
        self.pull_btn.setEnabled(idle and has_dev and bool(selected))
        self.delete_btn.setEnabled(idle and has_dev and bool(selected))
        self.rename_btn.setEnabled(idle and has_dev and len(selected) == 1)

    def _show_error(self, message: str) -> None:
        self.status.emit(self.strings["err_cmd"].format(message))
        QMessageBox.warning(self, self.strings["files_page_title"], message)

    # -- actions ----------------------------------------------------------
    def _pull(self) -> None:
        s = self.strings
        entries = self.selected_entries()
        if not entries:
            self.status.emit(s["files_no_selection"])
            return
        if len(entries) == 1 and not entries[0].is_dir:
            entry = entries[0]
            local_path, _ = QFileDialog.getSaveFileName(
                self, s["files_pull_save_title"], entry.name, s["files_push_filter"]
            )
            if not local_path:
                return
            self._set_busy(True)
            self.status.emit(f"{s['btn_pull']}: {entry.name}")

            def on_done(_output: str) -> None:
                self._set_busy(False)
                self.status.emit(s["files_pull_ok"].format(entry.name))
                self.open_dir(self._path)

            self.files.pull(
                self.device,
                entry.path,
                local_path,
                callback=on_done,
                error_callback=lambda err: (
                    self._set_busy(False),
                    self._show_error(err),
                ),
            )
            return

        local_dir = QFileDialog.getExistingDirectory(self, s["files_pull_dir_title"])
        if not local_dir:
            return
        worker = self.files.pull_many(
            self.device, [entry.path for entry in entries], local_dir
        )
        self._run_batch(worker, len(entries))

    def _push(self) -> None:
        s = self.strings
        if not self.device:
            return
        local_paths, _ = QFileDialog.getOpenFileNames(
            self, s["files_push_title"], "", s["files_push_filter"]
        )
        if not local_paths:
            return
        worker = self.files.push_many(self.device, local_paths, self._path)
        self._run_batch(worker, len(local_paths))

    def _mkdir(self) -> None:
        s = self.strings
        if not self.device:
            return
        name, ok = QInputDialog.getText(
            self, s["files_mkdir_title"], s["files_mkdir_prompt"]
        )
        if not ok:
            return
        name = name.strip()
        if not name:
            self.status.emit(s["files_name_required"])
            return
        if not is_valid_name(name):
            self.status.emit(s["files_invalid_name"])
            QMessageBox.warning(self, s["files_mkdir_title"], s["files_invalid_name"])
            return
        target = join_path(self._path, name)
        self._set_busy(True)
        self.status.emit(s["files_loading"])
        self.files.mkdir(
            self.device,
            target,
            callback=lambda _out: self._on_simple_done(),
            error_callback=lambda err: (self._set_busy(False), self._show_error(err)),
        )

    def _rename(self) -> None:
        s = self.strings
        entries = self.selected_entries()
        if len(entries) != 1:
            self.status.emit(s["files_no_selection"])
            return
        entry = entries[0]
        new_name, ok = QInputDialog.getText(
            self, s["files_rename_title"], s["files_rename_prompt"], text=entry.name
        )
        if not ok:
            return
        new_name = new_name.strip()
        if not new_name:
            self.status.emit(s["files_name_required"])
            return
        if not is_valid_name(new_name):
            self.status.emit(s["files_invalid_name"])
            QMessageBox.warning(self, s["files_rename_title"], s["files_invalid_name"])
            return
        new_path = join_path(parent_path(entry.path), new_name)
        self._set_busy(True)
        self.status.emit(s["files_loading"])
        self.files.rename(
            self.device,
            entry.path,
            new_path,
            callback=lambda _out: self._on_simple_done(),
            error_callback=lambda err: (self._set_busy(False), self._show_error(err)),
        )

    def _delete(self) -> None:
        s = self.strings
        entries = self.selected_entries()
        if not entries:
            self.status.emit(s["files_no_selection"])
            return
        shown = entries[:10]
        detail = "\n".join(f"• {entry.name}" for entry in shown)
        if len(entries) > len(shown):
            detail += "\n" + s["confirm_uninstall_more"].format(
                len(entries) - len(shown)
            )
        body = s["files_confirm_delete_body"].format(len(entries), detail)
        if any(entry.is_dir for entry in entries):
            body += "\n\n" + s["files_confirm_delete_folders_note"]
        answer = QMessageBox.question(
            self,
            s["files_confirm_delete_title"],
            body,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        worker = self.files.delete_many(self.device, [e.path for e in entries])
        self._run_batch(worker, len(entries))

    def _on_simple_done(self) -> None:
        self._set_busy(False)
        self.open_dir(self._path)

    # -- preview ----------------------------------------------------------
    def _preview(self) -> None:
        s = self.strings
        entries = self.selected_entries()
        if not entries:
            self.status.emit(s["files_no_selection"])
            return
        if len(entries) != 1:
            self.status.emit(s["files_preview_one"])
            return
        entry = entries[0]
        if entry.is_dir:
            self.open_dir(entry.path)
            return
        self._preview_entry(entry)

    def _preview_entry(self, entry: FileEntry) -> None:
        s = self.strings
        if not self.device:
            return
        if self._preview_root is None:
            self._preview_root = tempfile.mkdtemp(prefix="adb-app-preview-")
        self._preview_seq += 1
        local_dir = os.path.join(self._preview_root, str(self._preview_seq))
        os.makedirs(local_dir, exist_ok=True)
        local_path = os.path.join(local_dir, entry.name)
        self._set_busy(True)
        self.status.emit(s["preview_loading"].format(entry.name))
        self.files.pull(
            self.device,
            entry.path,
            local_path,
            callback=lambda _out: self._on_preview_ready(local_path, entry),
            error_callback=lambda err: (self._set_busy(False), self._show_error(err)),
        )

    def _on_preview_ready(self, local_path: str, entry: FileEntry) -> None:
        self._set_busy(False)
        if not os.path.exists(local_path):
            self._show_error(self.strings["preview_failed"])
            return
        if self._preview_dialog is not None:
            try:
                self._preview_dialog.close()
            except Exception:
                pass
            self._preview_dialog = None
        dialog = PreviewDialog(local_path, entry.name, self.strings, self)
        self._preview_dialog = dialog
        if hasattr(dialog, "finished"):
            dialog.finished.connect(lambda _result: self._on_preview_closed())
        dialog.show()

    def _on_preview_closed(self) -> None:
        self._preview_dialog = None

    # -- batch ------------------------------------------------------------
    def _run_batch(self, worker, total: int) -> None:
        if worker is None:
            return
        self._batch_failures = []
        self._batch_total = total
        self._batch_worker = worker
        self._set_busy(True)
        worker.progress.connect(self._on_batch_progress)
        worker.item_done.connect(self._on_batch_item)
        worker.done.connect(self._on_batch_done)

    def _on_batch_progress(self, done: int, total: int, label: str) -> None:
        self.status.emit(self.strings["batch_running"].format(done, total, label))

    def _on_batch_item(self, label: str, ok: bool, message: str) -> None:
        if not ok:
            self._batch_failures.append((label, message))

    def _on_batch_done(self) -> None:
        s = self.strings
        failed = len(self._batch_failures)
        succeeded = max(0, self._batch_total - failed)
        self._batch_worker = None
        self._set_busy(False)
        self.status.emit(s["files_done"].format(succeeded, failed))
        if self._batch_failures:
            preview = "\n".join(
                f"• {label}: {msg[:200]}" for label, msg in self._batch_failures[:15]
            )
            QMessageBox.warning(
                self,
                s["files_page_title"],
                s["batch_done_failures"].format(n=failed, items=preview),
            )
        self.open_dir(self._path)

    def shutdown(self) -> None:
        if self._batch_worker is not None and self._batch_worker.isRunning():
            self._batch_worker.cancel()
        if self._preview_dialog is not None:
            try:
                self._preview_dialog.close()
            except Exception:
                pass
            self._preview_dialog = None
        if self._preview_root:
            shutil.rmtree(self._preview_root, ignore_errors=True)
            self._preview_root = None
