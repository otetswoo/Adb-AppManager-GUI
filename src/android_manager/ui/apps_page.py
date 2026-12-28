"""Apps management page: package list, filters, details and batch actions."""

import os
from datetime import datetime
from typing import List

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QFont, QFontMetrics
from PyQt5.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.adb_controller import AdbController, PackageInfo, build_package_list
from ..core.adb_parser import parse_packages_with_paths
from ..core.app_export import export_package_list
from ..core.apk_labels import (
    LabelWorker,
    cache_key,
    load_label_cache,
)
from ..data.uad_loader import UADLoader, UADUpdateWorker
from ..utils.constants import THEME_DARK, TYPE_SYSTEM
from ..utils.themes import THEMES
from ..utils.threads import stop_thread
from .batch_dialog import BatchInputDialog
from .filter_bar import FilterBar
from .info_panel import InfoPanel
from .package_table import PackageTable
from .recommended_page import RecommendedPage


class AppsPage(QWidget):
    """Package management for one selected device."""

    back_requested = pyqtSignal()
    status = pyqtSignal(str)
    busy = pyqtSignal(bool)

    def __init__(
        self,
        adb: AdbController,
        uad_loader: UADLoader,
        strings: dict,
        parent=None,
    ):
        super().__init__(parent)
        self.adb = adb
        self.uad_loader = uad_loader
        self.strings = strings
        self.device = ""
        self._device_info = ""
        self.all_packages: List[PackageInfo] = []
        self._packages_output = ""
        self._busy = False
        self._batch_worker = None
        self._batch_total = 0
        self._batch_failures: List[tuple] = []
        self.language = "ru"
        self._label_worker = None
        self._label_generation = 0
        self._uad_worker = None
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
        self.title_label = QLabel(s["apps_page_title"])
        self.title_label.setObjectName("pageTitle")
        header.addWidget(self.title_label)
        self.device_label = QLabel("")
        self.device_label.setObjectName("dimLabel")
        header.addWidget(self.device_label)
        header.addStretch(1)
        self.uad_update_btn = QPushButton(s["btn_update_uad"])
        self.uad_update_btn.setObjectName("ghostButton")
        self.uad_update_btn.setToolTip(s["btn_update_uad_tip"])
        self.uad_update_btn.clicked.connect(self._update_uad_database)
        header.addWidget(self.uad_update_btn)
        root.addWidget(self.header_bar)

        self.tabs_bar = QWidget()
        tabs = QHBoxLayout(self.tabs_bar)
        tabs.setContentsMargins(0, 0, 0, 0)
        tabs.setSpacing(6)
        self.installed_tab = QPushButton(s["apps_tab_installed"])
        self.installed_tab.setObjectName("segmentButton")
        self.installed_tab.setCheckable(True)
        self.installed_tab.setChecked(True)
        self.installed_tab.clicked.connect(lambda: self._switch_tab(0))
        tabs.addWidget(self.installed_tab)
        self.recommended_tab = QPushButton(s["apps_tab_recommended"])
        self.recommended_tab.setObjectName("segmentButton")
        self.recommended_tab.setCheckable(True)
        self.recommended_tab.clicked.connect(lambda: self._switch_tab(1))
        tabs.addWidget(self.recommended_tab)
        tabs.addStretch(1)
        self._fit_tab_buttons()
        root.addWidget(self.tabs_bar)

        self.filter_bar = FilterBar()
        self.filter_bar.filter_changed.connect(self._apply_filters)
        self.filter_bar.select_all_requested.connect(self._select_all_visible)
        self.filter_bar.clear_selection_requested.connect(self._clear_selection)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(10)
        self.package_table = PackageTable()
        self.package_table.selection_changed.connect(self._on_selection_changed)
        self.package_table.package_selected.connect(self._show_package_info)
        splitter.addWidget(self.package_table)
        self.info_panel = InfoPanel()
        splitter.addWidget(self.info_panel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)

        self.action_bar = QFrame()
        self.action_bar.setObjectName("actionBar")
        actions = QHBoxLayout(self.action_bar)
        actions.setContentsMargins(14, 10, 14, 10)
        actions.setSpacing(8)

        self.refresh_btn = QPushButton(s["btn_refresh_apps"])
        self.refresh_btn.clicked.connect(self.load_packages)
        actions.addWidget(self.refresh_btn)
        self.install_btn = QPushButton(s["btn_install_apk"])
        self.install_btn.clicked.connect(self._install_apk)
        actions.addWidget(self.install_btn)
        self.export_btn = QPushButton(s["btn_export_apk"])
        self.export_btn.clicked.connect(self._export_apk)
        actions.addWidget(self.export_btn)
        self.export_list_btn = QPushButton(s["btn_export_list"])
        self.export_list_btn.clicked.connect(self._export_package_list)
        actions.addWidget(self.export_list_btn)
        self.batch_btn = QPushButton(s["batch_btn"])
        self.batch_btn.setToolTip(s["batch_btn_tip"])
        self.batch_btn.clicked.connect(self._open_batch_dialog)
        actions.addWidget(self.batch_btn)
        actions.addStretch(1)

        self.selected_label = QLabel(s["selected_count"].format(0))
        self.selected_label.setObjectName("dimLabel")
        actions.addWidget(self.selected_label)
        self.enable_btn = QPushButton(s["btn_enable"])
        self.enable_btn.clicked.connect(lambda: self._run_batch("enable"))
        actions.addWidget(self.enable_btn)
        self.disable_btn = QPushButton(s["btn_disable"])
        self.disable_btn.clicked.connect(lambda: self._run_batch("disable"))
        actions.addWidget(self.disable_btn)
        self.uninstall_btn = QPushButton(s["btn_uninstall"])
        self.uninstall_btn.setObjectName("dangerButton")
        self.uninstall_btn.clicked.connect(lambda: self._run_batch("uninstall"))
        actions.addWidget(self.uninstall_btn)

        self.installed_widget = QWidget()
        installed_layout = QVBoxLayout(self.installed_widget)
        installed_layout.setContentsMargins(0, 0, 0, 0)
        installed_layout.setSpacing(12)
        installed_layout.addWidget(self.filter_bar)
        installed_layout.addWidget(splitter, 1)
        installed_layout.addWidget(self.action_bar)

        self.recommended_page = RecommendedPage(self.adb, self.strings, self)
        self.recommended_page.set_language(self.language)
        self.recommended_page.status.connect(self.status.emit)

        self.content_stack = QStackedWidget()
        self.content_stack.addWidget(self.installed_widget)
        self.content_stack.addWidget(self.recommended_page)
        root.addWidget(self.content_stack, 1)

        self._update_action_states()

    def _fit_tab_buttons(self) -> None:
        for button in (self.installed_tab, self.recommended_tab):
            button.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
            font = QFont(button.font())
            font.setBold(True)
            width = QFontMetrics(font).horizontalAdvance(button.text()) + 44
            button.setMinimumWidth(max(72, width))

    def _switch_tab(self, index: int) -> None:
        self.content_stack.setCurrentIndex(index)
        self.installed_tab.setChecked(index == 0)
        self.recommended_tab.setChecked(index == 1)

    # -- device / localization / theme ------------------------------------
    def set_language(self, language: str) -> None:
        self.language = language or "ru"
        self.recommended_page.set_language(self.language)

    def set_device(self, serial: str, info: str) -> None:
        self._stop_label_worker()
        self.device = serial
        self._device_info = info
        self.device_label.setText(info or serial)
        self.all_packages = []
        self._packages_output = ""
        self.package_table.set_packages([])
        self.info_panel.clear()
        self.recommended_page.set_device(serial, info)
        self._update_action_states()

    def update_language(self, strings: dict) -> None:
        self.strings = strings
        self.back_btn.setText(strings["btn_back_device"])
        self.title_label.setText(strings["apps_page_title"])
        self.filter_bar.update_language(strings)
        self.package_table.update_language(strings)
        self.info_panel.update_language(strings)
        self.refresh_btn.setText(strings["btn_refresh_apps"])
        self.uad_update_btn.setToolTip(strings["btn_update_uad_tip"])
        self.uad_update_btn.setText(
            strings["uad_updating"]
            if self._uad_worker is not None
            else strings["btn_update_uad"]
        )
        self.install_btn.setText(strings["btn_install_apk"])
        self.export_btn.setText(strings["btn_export_apk"])
        self.export_list_btn.setText(strings["btn_export_list"])
        self.batch_btn.setText(strings["batch_btn"])
        self.batch_btn.setToolTip(strings["batch_btn_tip"])
        self.installed_tab.setText(strings["apps_tab_installed"])
        self.recommended_tab.setText(strings["apps_tab_recommended"])
        self._fit_tab_buttons()
        self.recommended_page.update_language(strings)
        self._update_action_states()

    def update_theme(self, theme: dict) -> None:
        self._theme = theme
        self.package_table.update_theme(theme)

    def _select_all_visible(self) -> None:
        self.package_table.select_all_visible()

    def _clear_selection(self) -> None:
        self.package_table.clear_selection()

    # -- loading ----------------------------------------------------------
    def load_packages(self) -> None:
        if not self.device:
            return
        self._set_busy(True)
        self.status.emit(self.strings["loading_pkgs"])
        self.adb.get_packages(
            self.device,
            callback=self._handle_packages,
            error_callback=self._handle_load_error,
        )

    def _handle_load_error(self, message: str) -> None:
        self._set_busy(False)
        self.status.emit(self.strings["err_cmd"].format(message))

    def _handle_packages(self, output: str) -> None:
        self._packages_output = output
        self.adb.get_disabled_packages(
            self.device,
            callback=self._handle_disabled_packages,
            error_callback=self._handle_load_error,
        )

    def _handle_disabled_packages(self, output: str) -> None:
        packages_map = parse_packages_with_paths(self._packages_output)
        cache = load_label_cache()
        labels = {}
        pending = []
        for package, remote_path in packages_map.items():
            label = cache.get(cache_key(package, remote_path, self.language), "")
            if label:
                labels[package] = label
            else:
                pending.append((package, remote_path))
        self.all_packages = build_package_list(
            self._packages_output, output, labels=labels
        )
        self._apply_filters()
        self._set_busy(False)
        self.status.emit(self.strings["loaded_count"].format(len(self.all_packages)))
        self._start_label_worker(pending)

    def _apply_filters(self) -> None:
        search = self.filter_bar.get_search_text()
        type_filter = self.filter_bar.get_type_filter()
        status_filter = self.filter_bar.get_status_filter()
        filtered = [
            pkg
            for pkg in self.all_packages
            if (
                not search
                or search in pkg.package.lower()
                or search in (pkg.label or "").lower()
            )
            and (type_filter == "all" or pkg.app_type == type_filter)
            and (status_filter == "all" or pkg.status == status_filter)
        ]
        self.package_table.set_packages(filtered, known_packages=self.all_packages)
        self._update_action_states()
        if filtered:
            current = self.package_table.get_selected_package()
            if current:
                self._show_package_info(current)
        else:
            self.info_panel.clear()

    def _show_package_info(self, package: str) -> None:
        app = next((p for p in self.all_packages if p.package == package), None)
        if app is None:
            return
        uad_info = self.uad_loader.get_app_info(package)
        self.info_panel.show_package(app, uad_info, self.strings)

    def _on_selection_changed(self, _packages: list) -> None:
        self._update_action_states()

    # -- state ------------------------------------------------------------
    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.busy.emit(busy)
        self._update_action_states()

    def _update_action_states(self) -> None:
        s = self.strings
        device = self.device
        count = self.package_table.checked_count()
        idle = not self._busy
        self.refresh_btn.setEnabled(idle and bool(device))
        self.install_btn.setEnabled(idle and bool(device))
        self.export_btn.setEnabled(idle and count > 0 and bool(device))
        self.batch_btn.setEnabled(idle and bool(device) and bool(self.all_packages))
        self.enable_btn.setEnabled(idle and count > 0 and bool(device))
        self.disable_btn.setEnabled(idle and count > 0 and bool(device))
        self.uninstall_btn.setEnabled(idle and count > 0 and bool(device))
        self.enable_btn.setText(
            s["btn_enable_n"].format(count) if count else s["btn_enable"]
        )
        self.disable_btn.setText(
            s["btn_disable_n"].format(count) if count else s["btn_disable"]
        )
        self.uninstall_btn.setText(
            s["btn_uninstall_n"].format(count) if count else s["btn_uninstall"]
        )
        self.selected_label.setText(s["selected_count"].format(count))

    # -- label loading ----------------------------------------------------
    def _start_label_worker(self, pending) -> None:
        if not pending or not self.device:
            return
        self._label_generation += 1
        generation = self._label_generation
        worker = LabelWorker(self.device, pending, self.language, self)
        self._label_worker = worker
        worker.label_ready.connect(
            lambda pkg, label, g=generation: self._on_label_ready(g, pkg, label)
        )
        worker.progress.connect(
            lambda done, total, g=generation: self._on_label_progress(g, done, total)
        )
        worker.completed.connect(lambda g=generation: self._on_label_completed(g))
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _on_label_progress(self, generation: int, done: int, total: int) -> None:
        if generation != self._label_generation:
            return
        self.status.emit(self.strings["labels_progress"].format(done, total))

    def _on_label_ready(self, generation: int, package: str, label: str) -> None:
        if generation != self._label_generation:
            return
        for pkg in self.all_packages:
            if pkg.package == package:
                pkg.label = label
                break
        search = self.filter_bar.get_search_text()
        if search and search in label.lower():
            self._apply_filters()
        else:
            self.package_table.update_label(package, label)

    def _on_label_completed(self, generation: int) -> None:
        if generation != self._label_generation:
            return
        self._label_worker = None
        self.status.emit(self.strings["loaded_count"].format(len(self.all_packages)))

    def _stop_label_worker(self) -> None:
        self._label_generation += 1
        worker = self._label_worker
        self._label_worker = None
        if worker is not None:
            stop_thread(worker, timeout_ms=1500)

    # -- batch input ------------------------------------------------------
    def _open_batch_dialog(self) -> None:
        if not self.all_packages:
            return
        dialog = BatchInputDialog(self.all_packages, self.strings, self)
        if dialog.exec_() != QDialog.Accepted:
            return
        names = dialog.matched
        if not names:
            return
        if dialog.action != "mark":
            self.package_table.clear_selection()
        marked = self.package_table.check_packages(names)
        if dialog.action == "mark":
            self.status.emit(self.strings["batch_marked"].format(len(marked)))
        else:
            self._run_batch(dialog.action)

    # -- single actions ---------------------------------------------------
    def _install_apk(self) -> None:
        s = self.strings
        if not self.device:
            self.status.emit(s["err_no_dev"])
            return
        file_path, _ = QFileDialog.getOpenFileName(
            self, s["install_dialog_title"], "", s["install_dialog_filter"]
        )
        if not file_path:
            return
        self._set_busy(True)

        def on_output(output: str) -> None:
            self._set_busy(False)
            if "success" in output.lower():
                QMessageBox.information(self, s["btn_install_apk"], s["install_ok"])
            else:
                QMessageBox.warning(self, s["btn_install_apk"], output)
            self.load_packages()

        def on_error(message: str) -> None:
            self._set_busy(False)
            QMessageBox.critical(
                self, s["btn_install_apk"], s["install_err"].format(message)
            )

        self.adb.install_apk(
            self.device, file_path, callback=on_output, error_callback=on_error
        )

    def _export_apk(self) -> None:
        s = self.strings
        if not self.device:
            self.status.emit(s["err_no_dev"])
            return
        checked = self.package_table.checked_packages()
        package = (
            checked[0]
            if len(checked) == 1
            else self.package_table.get_selected_package()
        )
        if len(checked) > 1 or not package:
            self.status.emit(s["export_select_one"])
            return
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            s["export_dialog_title"],
            f"{package}.apk",
            s["install_dialog_filter"],
        )
        if not file_path:
            return
        self._set_busy(True)

        def on_output(output: str) -> None:
            self._set_busy(False)
            if os.path.exists(file_path):
                QMessageBox.information(
                    self, s["btn_export_apk"], s["export_ok"].format(file_path)
                )
            else:
                QMessageBox.critical(
                    self,
                    s["btn_export_apk"],
                    s["export_err"].format(output.strip() or "—"),
                )
            self.load_packages()

        def on_error(message: str) -> None:
            self._set_busy(False)
            QMessageBox.critical(
                self, s["btn_export_apk"], s["export_err"].format(message)
            )

        self.adb.export_apk(
            self.device,
            package,
            file_path,
            callback=on_output,
            error_callback=on_error,
        )

    def _export_package_list(self) -> None:
        s = self.strings
        if not self.all_packages:
            self.status.emit(s["export_list_empty"])
            return
        serial = self.device or "device"
        safe_serial = "".join(
            ch if ch.isalnum() or ch in "._-" else "_" for ch in serial
        )
        stamp = datetime.now().strftime("%Y%m%d-%H%M")
        default_name = f"apps-{safe_serial}-{stamp}.md"
        file_path, selected_filter = QFileDialog.getSaveFileName(
            self,
            s["export_list_dialog_title"],
            default_name,
            s["export_list_filter"],
        )
        if not file_path:
            return
        if not os.path.splitext(file_path)[1]:
            chosen = selected_filter.lower()
            if "json" in chosen:
                file_path += ".json"
            elif "csv" in chosen:
                file_path += ".csv"
            elif "txt" in chosen:
                file_path += ".txt"
            else:
                file_path += ".md"
        try:
            export_package_list(
                file_path,
                self.all_packages,
                uad_loader=self.uad_loader,
                serial=self.device,
                device_info=self._device_info,
            )
        except Exception as exc:
            text = s["export_list_err"].format(exc)
            self.status.emit(text)
            QMessageBox.critical(self, s["btn_export_list"], text)
            return
        text = s["export_list_ok"].format(file_path)
        self.status.emit(text)
        QMessageBox.information(self, s["btn_export_list"], text)

    # -- batch actions ----------------------------------------------------
    def _run_batch(self, action: str) -> None:
        s = self.strings
        if not self.device:
            self.status.emit(s["err_no_dev"])
            return
        packages = self.package_table.checked_packages()
        if not packages:
            self.status.emit(s["err_no_selection"])
            return
        if action == "uninstall" and not self._confirm_uninstall(packages):
            return

        self._batch_failures = []
        self._batch_total = len(packages)
        self._set_busy(True)

        if action == "uninstall":
            worker = self.adb.uninstall_many(self.device, packages)
        else:
            worker = self.adb.change_package_state_many(self.device, action, packages)

        if worker is None:
            self._set_busy(False)
            self.status.emit(s["err_cmd"].format(s["err_no_selection"]))
            return
        self._batch_worker = worker
        worker.progress.connect(self._on_batch_progress)
        worker.item_done.connect(self._on_batch_item)
        worker.done.connect(self._on_batch_done)

    def _confirm_uninstall(self, packages: List[str]) -> bool:
        s = self.strings
        total = len(packages)
        shown = packages[:10]
        detail = "\n".join(f"• {name}" for name in shown)
        if total > len(shown):
            detail += "\n" + s["confirm_uninstall_more"].format(total - len(shown))
        text = s["confirm_uninstall_body"].format(total, detail)
        has_system = any(
            p.app_type == TYPE_SYSTEM and p.package in packages
            for p in self.all_packages
        )
        if has_system:
            text += "\n\n" + s["confirm_sys"]
        answer = QMessageBox.question(
            self,
            s["confirm_uninstall_title"],
            text,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        return answer == QMessageBox.Yes

    def _on_batch_progress(self, done: int, total: int, label: str) -> None:
        self.status.emit(self.strings["batch_running"].format(done, total, label))

    def _on_batch_item(self, label: str, ok: bool, message: str) -> None:
        if not ok:
            self._batch_failures.append((label, message))

    def _on_batch_done(self) -> None:
        s = self.strings
        total = self._batch_total
        failed = len(self._batch_failures)
        succeeded = max(0, total - failed)
        self._batch_worker = None
        self._set_busy(False)
        self.package_table.clear_selection()
        self.status.emit(s["batch_done"].format(succeeded, failed))
        if self._batch_failures:
            preview = "\n".join(
                f"• {label}: {msg[:200]}" for label, msg in self._batch_failures[:15]
            )
            QMessageBox.warning(
                self,
                s["batch_done"],
                s["batch_done_failures"].format(n=failed, items=preview),
            )
        self.load_packages()

    # -- UAD database update ----------------------------------------------
    def _update_uad_database(self) -> None:
        if self._uad_worker is not None:
            return
        s = self.strings
        self.uad_update_btn.setEnabled(False)
        self.uad_update_btn.setText(s["uad_updating"])
        self.status.emit(s["uad_updating"])
        worker = UADUpdateWorker(self.uad_loader, parent=self)
        self._uad_worker = worker
        worker.succeeded.connect(self._on_uad_update_succeeded)
        worker.failed.connect(self._on_uad_update_failed)
        worker.finished.connect(self._on_uad_update_finished)
        worker.start()

    def _on_uad_update_succeeded(self, count: int) -> None:
        s = self.strings
        text = s["uad_updated"].format(count)
        self.status.emit(text)
        selected = self.package_table.get_selected_package()
        if selected:
            self._show_package_info(selected)
        QMessageBox.information(self, s["btn_update_uad"], text)

    def _on_uad_update_failed(self, message: str) -> None:
        s = self.strings
        text = s["uad_update_failed"].format(message)
        self.status.emit(text)
        QMessageBox.warning(self, s["btn_update_uad"], text)

    def _on_uad_update_finished(self) -> None:
        worker = self._uad_worker
        self._uad_worker = None
        self.uad_update_btn.setEnabled(True)
        self.uad_update_btn.setText(self.strings["btn_update_uad"])
        if worker is not None:
            worker.deleteLater()

    # -- lifecycle --------------------------------------------------------
    def shutdown(self) -> None:
        self._stop_label_worker()
        if self._batch_worker is not None and self._batch_worker.isRunning():
            self._batch_worker.cancel()
        worker = self._uad_worker
        self._uad_worker = None
        if worker is not None:
            try:
                worker.finished.disconnect(self._on_uad_update_finished)
            except TypeError:
                pass
            stop_thread(worker, timeout_ms=2000)
        self.recommended_page.shutdown()
