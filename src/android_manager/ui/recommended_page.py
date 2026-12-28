"""Recommended apps subsection: curated app buttons with download and install."""

from typing import Dict, Optional

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPixmap
from PyQt5.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)

from ..core.recommended_apps import (
    RecommendedApp,
    RecommendedInstallWorker,
    apps_for_category,
)
from ..utils.threads import stop_thread


class RecommendedPage(QWidget):
    """Curated list of useful apps split into Phone and TV categories."""

    status = pyqtSignal(str)
    installed = pyqtSignal(str)

    def __init__(self, adb, strings: dict, parent=None):
        super().__init__(parent)
        self.adb = adb
        self.strings = strings
        self.language = "ru"
        self.device = ""
        self.category = "phone"
        self._worker: Optional[RecommendedInstallWorker] = None
        self._busy_app: Optional[RecommendedApp] = None
        self._built_category = ""
        self._buttons: Dict[str, QPushButton] = {}
        self._build_ui()
        self._rebuild_buttons()

    # -- UI ---------------------------------------------------------------
    def _build_ui(self) -> None:
        s = self.strings
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        self.title_label = QLabel(s["recommended_title"])
        self.title_label.setObjectName("cardTitle")
        root.addWidget(self.title_label)
        self.subtitle_label = QLabel(s["recommended_subtitle"])
        self.subtitle_label.setObjectName("hintLabel")
        self.subtitle_label.setWordWrap(True)
        root.addWidget(self.subtitle_label)

        categories = QHBoxLayout()
        categories.setSpacing(8)
        self.category_group = QButtonGroup(self)
        self.category_group.setExclusive(True)
        self.phone_btn = QPushButton(s["recommended_category_phone"])
        self.phone_btn.setObjectName("segmentButton")
        self.phone_btn.setCheckable(True)
        self.phone_btn.setChecked(True)
        self.phone_btn.clicked.connect(lambda: self._select_category("phone"))
        self.category_group.addButton(self.phone_btn)
        categories.addWidget(self.phone_btn)
        self.tv_btn = QPushButton(s["recommended_category_tv"])
        self.tv_btn.setObjectName("segmentButton")
        self.tv_btn.setCheckable(True)
        self.tv_btn.clicked.connect(lambda: self._select_category("tv"))
        self.category_group.addButton(self.tv_btn)
        categories.addWidget(self.tv_btn)
        categories.addStretch(1)
        self._fit_segment_buttons()
        root.addLayout(categories)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.grid_container = None
        self.grid_layout = None
        root.addWidget(self.scroll_area, 1)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setTextVisible(False)
        root.addWidget(self.progress_bar)

    def _fallback_icon(self, title: str) -> QIcon:
        pix = QPixmap(64, 64)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setBrush(QColor("#3584e4"))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(2, 2, 60, 60, 14, 14)
        font = QFont()
        font.setBold(True)
        font.setPointSize(20)
        painter.setFont(font)
        painter.setPen(QColor("#ffffff"))
        initials = "".join(part[0] for part in title.split()[:2]).upper() or "?"
        painter.drawText(pix.rect(), Qt.AlignCenter, initials)
        painter.end()
        return QIcon(pix)

    def _make_button(self, app: RecommendedApp) -> QPushButton:
        button = QPushButton(
            f"{app.title(self.language)}\n{app.description(self.language)}"
        )
        button.setObjectName("recommendedAppButton")
        icon = QIcon(app.icon_path) if app.icon_path else QIcon()
        if icon.isNull():
            icon = self._fallback_icon(app.title(self.language))
        button.setIcon(icon)
        button.setIconSize(QSize(56, 56))
        button.setMinimumHeight(92)
        button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        button.setCursor(Qt.PointingHandCursor)
        button.setToolTip(app.source_url)
        button.clicked.connect(lambda _checked=False, a=app: self._on_app_clicked(a))
        self._buttons[app.id] = button
        return button

    def _rebuild_buttons(self) -> None:
        old = self.scroll_area.takeWidget()
        if old is not None:
            old.hide()
            old.setParent(None)
            old.deleteLater()
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        grid = QGridLayout(container)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self._buttons = {}
        apps = apps_for_category(self.category)
        for index, app in enumerate(apps):
            grid.addWidget(self._make_button(app), index // 2, index % 2)
        rows = (len(apps) + 1) // 2
        grid.addItem(
            QSpacerItem(1, 1, QSizePolicy.Minimum, QSizePolicy.Expanding), rows, 0, 1, 2
        )
        grid.setRowStretch(rows, 1)
        self.scroll_area.setWidget(container)
        self.grid_container = container
        self.grid_layout = grid
        self._built_category = self.category
        self._update_buttons_enabled(self._worker is None)

    def _fit_segment_buttons(self) -> None:
        for button in (self.phone_btn, self.tv_btn):
            button.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
            font = QFont(button.font())
            font.setBold(True)
            width = QFontMetrics(font).horizontalAdvance(button.text()) + 44
            button.setMinimumWidth(max(72, width))

    def _select_category(self, category: str) -> None:
        if category == self.category:
            return
        self.category = category
        self.phone_btn.setChecked(category == "phone")
        self.tv_btn.setChecked(category == "tv")
        self._rebuild_buttons()

    # -- device / localization --------------------------------------------
    def set_device(self, serial: str, info: str) -> None:
        self.device = serial

    def set_language(self, language: str) -> None:
        language = language or "ru"
        if language != self.language:
            self.language = language
            self._rebuild_buttons()

    def update_language(self, strings: dict) -> None:
        self.strings = strings
        self.title_label.setText(strings["recommended_title"])
        self.subtitle_label.setText(strings["recommended_subtitle"])
        self.phone_btn.setText(strings["recommended_category_phone"])
        self.tv_btn.setText(strings["recommended_category_tv"])
        self._fit_segment_buttons()
        self._rebuild_buttons()

    # -- installation -----------------------------------------------------
    def _update_buttons_enabled(self, enabled: bool) -> None:
        for button in self._buttons.values():
            button.setEnabled(enabled)

    def _on_app_clicked(self, app: RecommendedApp) -> None:
        if self._worker is not None:
            return
        s = self.strings
        if not self.device:
            self._set_status(s["recommended_no_device"])
            return
        title = app.title(self.language)
        answer = QMessageBox.question(
            self,
            s["recommended_confirm_title"],
            s["recommended_confirm_text"].format(title, self.device),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self._busy_app = app
        self._set_status(s["recommended_stage_resolve"].format(title))
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setVisible(True)
        self._update_buttons_enabled(False)
        worker = RecommendedInstallWorker(app, self.device, parent=self)
        worker.stage.connect(self._on_stage)
        worker.progress.connect(self._on_progress)
        worker.succeeded.connect(self._on_succeeded)
        worker.failed.connect(self._on_failed)
        worker.finished.connect(self._on_worker_finished)
        self._worker = worker
        worker.start()

    def _set_status(self, text: str) -> None:
        # The main window status bar is the only surface for download status.
        if text:
            self.status.emit(text)

    def _on_stage(self, stage: str) -> None:
        if self._busy_app is None:
            return
        title = self._busy_app.title(self.language)
        key = {
            "resolve": "recommended_stage_resolve",
            "download": "recommended_stage_download",
            "install": "recommended_stage_install",
        }.get(stage)
        if key:
            self._set_status(self.strings[key].format(title))
        if stage == "download":
            self.progress_bar.setRange(0, 0)
        elif stage == "install":
            self.progress_bar.setRange(0, 0)

    def _on_progress(self, done: int, total: int) -> None:
        if self._busy_app is None:
            return
        if total > 0:
            self.progress_bar.setRange(0, total)
            self.progress_bar.setValue(min(done, total))
            percent = int(done * 100 / total)
            self._set_status(
                self.strings["recommended_stage_download_progress"].format(
                    self._busy_app.title(self.language), percent
                )
            )
        else:
            self.progress_bar.setRange(0, 0)

    def _on_succeeded(self, apk_name: str) -> None:
        app = self._busy_app
        if app is None:
            return
        title = app.title(self.language)
        text = self.strings["recommended_installed"].format(title)
        self._set_status(text)
        QMessageBox.information(
            self,
            self.strings["recommended_done_title"],
            self.strings["recommended_installed_msg"].format(title),
        )
        self.installed.emit(app.id)

    def _on_failed(self, message: str) -> None:
        app = self._busy_app
        if app is None:
            return
        title = app.title(self.language)
        text = self.strings["recommended_failed"].format(title, message)
        self._set_status(text)
        QMessageBox.warning(
            self,
            self.strings["recommended_error_title"],
            text,
        )

    def _on_worker_finished(self) -> None:
        worker = self._worker
        self._worker = None
        self._busy_app = None
        self.progress_bar.setVisible(False)
        self._update_buttons_enabled(True)
        if worker is not None:
            worker.deleteLater()

    def shutdown(self) -> None:
        worker = self._worker
        self._worker = None
        if worker is not None:
            try:
                worker.finished.disconnect(self._on_worker_finished)
            except TypeError:
                pass
            stop_thread(worker, timeout_ms=2000)
