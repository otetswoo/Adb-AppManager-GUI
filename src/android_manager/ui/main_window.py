"""Main application window with page navigation.

Flow: devices home screen -> device hub (screen / apps / files) -> work page.
"""

import os
from typing import Optional

from PyQt5.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.adb_controller import AdbController
from ..data.uad_loader import UADLoader
from ..utils.constants import (
    APP_NAME,
    LANG_AUTO,
    LANG_EN,
    LANG_RU,
    THEME_DARK,
    THEME_LIGHT,
)
from ..utils.i18n import get_strings
from ..utils.locale import resolve_language
from ..utils.settings import AppSettings
from ..utils.themes import (
    THEMES,
    build_palette,
    build_stylesheet,
    set_active_theme,
)
from .adwaita import AdwaitaComboBox
from .apps_page import AppsPage
from .device_page import DevicePage
from .devices_page import DevicesPage
from .files_page import FilesPage
from .mirror_page import MirrorPage


class MainWindow(QMainWindow):
    """Android App Manager main window."""

    PAGE_DEVICES = 0
    PAGE_DEVICE = 1
    PAGE_APPS = 2
    PAGE_FILES = 3
    PAGE_MIRROR = 4

    def __init__(self, settings: Optional[AppSettings] = None, parent=None):
        super().__init__(parent)
        self.settings = settings or AppSettings()
        self.adb = AdbController(self)
        self.uad_loader = UADLoader()
        self.uad_loader.load_lists()
        self.current_device = ""
        self.current_theme = (
            self.settings.theme if self.settings.theme in THEMES else THEME_DARK
        )
        self.current_lang = resolve_language(self.settings.language)
        self.strings = get_strings(self.current_lang)
        self._busy = False

        self._build_ui()
        self._apply_theme()
        self._update_language()
        self.devices_page.refresh()

    # -- UI construction --------------------------------------------------
    def _build_ui(self) -> None:
        self.setWindowTitle(APP_NAME)
        self.resize(1180, 780)
        self._apply_window_icon()

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 10)
        root.setSpacing(12)

        self.header_bar = QFrame()
        self.header_bar.setObjectName("headerBar")
        header = QHBoxLayout(self.header_bar)
        header.setContentsMargins(16, 10, 16, 10)
        header.setSpacing(12)

        self.title_label = QLabel(APP_NAME)
        self.title_label.setObjectName("appTitle")
        header.addWidget(self.title_label)
        self.subtitle_label = QLabel()
        self.subtitle_label.setObjectName("appSubtitle")
        header.addWidget(self.subtitle_label)
        header.addStretch(1)

        self.theme_combo = AdwaitaComboBox()
        self.theme_combo.addItem("", THEME_DARK)
        self.theme_combo.addItem("", THEME_LIGHT)
        self.theme_combo.currentIndexChanged.connect(self._change_theme)
        header.addWidget(self.theme_combo)

        self.lang_combo = AdwaitaComboBox()
        self.lang_combo.addItem("", LANG_AUTO)
        self.lang_combo.addItem("", LANG_EN)
        self.lang_combo.addItem("", LANG_RU)
        self.lang_combo.currentIndexChanged.connect(self._change_language)
        header.addWidget(self.lang_combo)

        root.addWidget(self.header_bar)

        self.stack = QStackedWidget()
        self.devices_page = DevicesPage(self.adb, self.strings)
        self.device_page = DevicePage(self.strings)
        self.apps_page = AppsPage(self.adb, self.uad_loader, self.strings)
        self.files_page = FilesPage(self.adb, self.strings)
        self.mirror_page = MirrorPage(self.adb, self.strings)

        self.stack.addWidget(self.devices_page)   # PAGE_DEVICES = 0
        self.stack.addWidget(self.device_page)    # PAGE_DEVICE = 1
        self.stack.addWidget(self.apps_page)      # PAGE_APPS = 2
        self.stack.addWidget(self.files_page)     # PAGE_FILES = 3
        self.stack.addWidget(self.mirror_page)    # PAGE_MIRROR = 4
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(16, 0, 16, 0)
        content_layout.setSpacing(0)
        content_layout.addWidget(self.stack)
        root.addWidget(content, 1)

        self.devices_page.device_opened.connect(self._open_device)
        self.devices_page.status.connect(self._set_status)
        self.devices_page.busy.connect(self._set_busy)
        self.device_page.back_requested.connect(self._show_devices)
        self.device_page.mode_selected.connect(self._open_mode)
        for page in (self.apps_page, self.files_page):
            page.back_requested.connect(self._show_hub)
            page.status.connect(self._set_status)
            page.busy.connect(self._set_busy)
        self.mirror_page.back_requested.connect(self._show_hub)
        self.mirror_page.status.connect(self._set_status)

        self.status_label = QLabel("")
        self.statusBar().addWidget(self.status_label, 1)
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedWidth(220)
        self.progress_bar.setVisible(False)
        self.statusBar().addPermanentWidget(self.progress_bar)

    def _apply_window_icon(self) -> None:
        from PyQt5.QtGui import QIcon

        icon_path = os.path.join(os.path.dirname(__file__), "icons", "icon-256.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

    # -- theme / language -------------------------------------------------
    def _apply_theme(self) -> None:
        theme = THEMES[self.current_theme]
        set_active_theme(theme)
        app = QApplication.instance()
        if app is not None:
            app.setPalette(build_palette(theme))
            app.setStyleSheet(build_stylesheet(theme))
        self.apps_page.update_theme(theme)
        self.files_page.update_theme(theme)

    def _update_language(self) -> None:
        s = self.strings
        self.setWindowTitle(s["window_title"])
        self.title_label.setText(s["app_title"])
        self.subtitle_label.setText(s["app_subtitle"])

        self.theme_combo.blockSignals(True)
        self.theme_combo.setItemText(0, s["theme_dark"])
        self.theme_combo.setItemText(1, s["theme_light"])
        self.theme_combo.setCurrentIndex(self.theme_combo.findData(self.current_theme))
        self.theme_combo.blockSignals(False)

        self.lang_combo.blockSignals(True)
        self.lang_combo.setItemText(0, s["lang_auto"])
        self.lang_combo.setItemText(1, "English")
        self.lang_combo.setItemText(2, "Русский")
        self.lang_combo.setCurrentIndex(self.lang_combo.findData(self.settings.language))
        self.lang_combo.blockSignals(False)

        self.devices_page.update_language(s)
        self.device_page.update_language(s)
        self.apps_page.set_language(self.current_lang)
        self.apps_page.update_language(s)
        self.files_page.update_language(s)
        self.mirror_page.update_language(s)

    def _change_language(self, index: int) -> None:
        if index < 0:
            return
        setting = self.lang_combo.itemData(index)
        self.settings.language = setting
        self.current_lang = resolve_language(setting)
        self.strings = get_strings(self.current_lang)
        self._update_language()

    def _change_theme(self, index: int) -> None:
        if index < 0:
            return
        theme = self.theme_combo.itemData(index)
        if theme not in THEMES:
            return
        self.current_theme = theme
        self.settings.theme = theme
        self._apply_theme()

    # -- status / busy ----------------------------------------------------
    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.progress_bar.setVisible(busy)
        self.progress_bar.setRange(0, 0 if busy else 1)
        self.progress_bar.setValue(0)

    # -- navigation -------------------------------------------------------
    def _open_device(self, serial: str) -> None:
        self.current_device = serial
        info = self.devices_page.get_info(serial) or serial
        self.device_page.set_device(serial, info)
        self.stack.setCurrentIndex(self.PAGE_DEVICE)
        self._set_status(self.strings["ready"])

    def _open_mode(self, mode: str) -> None:
        serial = self.current_device
        if not serial:
            return
        info = self.devices_page.get_info(serial) or serial
        if mode == "apps":
            self.apps_page.set_device(serial, info)
            self.stack.setCurrentIndex(self.PAGE_APPS)
            self.apps_page.load_packages()
        elif mode == "files":
            self.files_page.set_device(serial, info)
            self.stack.setCurrentIndex(self.PAGE_FILES)
            self.files_page.refresh()
        elif mode == "mirror":
            self.mirror_page.set_device(serial, info)
            self.stack.setCurrentIndex(self.PAGE_MIRROR)

    def _show_hub(self) -> None:
        if self.stack.currentIndex() == self.PAGE_MIRROR:
            self.mirror_page.on_leave()
        self.stack.setCurrentIndex(self.PAGE_DEVICE)

    def _show_devices(self) -> None:
        if self.stack.currentIndex() == self.PAGE_MIRROR:
            self.mirror_page.on_leave()
        self.stack.setCurrentIndex(self.PAGE_DEVICES)

    # -- lifecycle --------------------------------------------------------
    def closeEvent(self, event) -> None:
        self.mirror_page.shutdown()
        self.apps_page.shutdown()
        self.files_page.shutdown()
        self.adb.cleanup()
        super().closeEvent(event)
