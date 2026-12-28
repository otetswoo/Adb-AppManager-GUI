"""Main application window with page navigation.

Flow: devices home screen -> device hub (screen / apps / files) -> work page.
"""

import os
from typing import Optional

from PyQt5.QtCore import QEvent, QPointF, QRect, QRectF, Qt
from PyQt5.QtGui import QColor, QPainter, QPen
from PyQt5.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.adb_controller import AdbController
from ..data.uad_loader import UADLoader
from ..utils.constants import (
    APP_ID,
    APP_NAME,
    APP_VERSION,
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
    get_active_theme,
    set_active_theme,
)
from .adwaita import AdwaitaComboBox
from .apps_page import AppsPage
from .device_page import DevicePage
from .devices_page import DevicesPage
from .files_page import FilesPage


def load_app_icon():
    """Return the installed theme icon, or the bundled icon when run from source."""
    from PyQt5.QtGui import QIcon

    icon = QIcon.fromTheme(APP_ID)
    if icon.isNull():
        icon_path = os.path.join(os.path.dirname(__file__), "icons", "icon-256.png")
        if os.path.exists(icon_path):
            icon = QIcon(icon_path)
    return icon


class WindowControlButton(QPushButton):
    """Adwaita / GNOME-style circular window control button."""

    def __init__(self, kind: str, parent=None):
        super().__init__(parent)
        self._kind = kind
        self._theme = None
        self.setFixedSize(24, 24)
        self.setFocusPolicy(Qt.NoFocus)
        self.setAttribute(Qt.WA_Hover, True)
        self.setStyleSheet(
            "background: transparent; border: none; padding: 0; min-height: 0;"
        )

    def set_kind(self, kind: str) -> None:
        self._kind = kind
        self.update()

    def set_theme(self, theme: dict) -> None:
        self._theme = theme
        self.update()

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self.update()

    def mousePressEvent(self, event) -> None:
        super().mousePressEvent(event)
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        super().mouseReleaseEvent(event)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        theme = self._theme or get_active_theme()
        rect = QRectF(self.rect())
        hovered = self.underMouse()
        pressed = self.isDown()
        if self._kind == "close" and hovered:
            background = QColor(theme["red"])
            if pressed:
                background = background.darker(115)
            painter.setPen(Qt.NoPen)
            painter.setBrush(background)
            painter.drawEllipse(rect.adjusted(1, 1, -1, -1))
            foreground = QColor(theme["accent_text"])
        else:
            if hovered or pressed:
                key = "button_active" if pressed else "button_hover"
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(theme[key]))
                painter.drawEllipse(rect.adjusted(1, 1, -1, -1))
            foreground = QColor(theme["text"] if hovered else theme["text_dim"])

        pen = QPen(foreground, 1.6)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        cx = rect.center().x()
        cy = rect.center().y()
        if self._kind == "minimize":
            painter.drawLine(QPointF(cx - 4.5, cy + 3.5), QPointF(cx + 4.5, cy + 3.5))
        elif self._kind == "maximize":
            painter.drawRoundedRect(QRectF(cx - 4.5, cy - 4.5, 9, 9), 2, 2)
        elif self._kind == "restore":
            painter.drawRoundedRect(QRectF(cx - 5, cy - 2.5, 7.5, 7.5), 1.8, 1.8)
            painter.drawLine(QPointF(cx - 2.5, cy - 4.5), QPointF(cx + 4.5, cy - 4.5))
            painter.drawLine(QPointF(cx + 4.5, cy - 4.5), QPointF(cx + 4.5, cy + 2.5))
        elif self._kind == "close":
            painter.drawLine(QPointF(cx - 4, cy - 4), QPointF(cx + 4, cy + 4))
            painter.drawLine(QPointF(cx + 4, cy - 4), QPointF(cx - 4, cy + 4))
        painter.end()


class WindowHeaderBar(QFrame):
    """Adwaita-like draggable title bar for the frameless window."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._drag_offset = None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            window = self.window()
            if hasattr(window, "_begin_system_move") and window._begin_system_move():
                event.accept()
                return
            self._drag_offset = event.globalPos() - window.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.window().move(event.globalPos() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            window = self.window()
            if hasattr(window, "toggle_maximize"):
                window.toggle_maximize()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class WindowRoot(QWidget):
    """Transparent outer container handling resize on frameless window edges."""

    RESIZE_MARGIN = 6

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self._window = window
        self._resize_edges = 0
        self._start_geom = None
        self._start_pos = None
        self.setObjectName("windowRoot")
        self.setMouseTracking(True)

    def _edges_at(self, pos) -> int:
        edges = 0
        margin = self.RESIZE_MARGIN
        if pos.x() <= margin:
            edges |= int(Qt.LeftEdge)
        elif pos.x() >= self.width() - margin:
            edges |= int(Qt.RightEdge)
        if pos.y() <= margin:
            edges |= int(Qt.TopEdge)
        elif pos.y() >= self.height() - margin:
            edges |= int(Qt.BottomEdge)
        return edges

    def _update_cursor(self, edges: int) -> None:
        left = int(Qt.LeftEdge)
        right = int(Qt.RightEdge)
        top = int(Qt.TopEdge)
        bottom = int(Qt.BottomEdge)
        if edges in (left | top, right | bottom):
            self.setCursor(Qt.SizeFDiagCursor)
        elif edges in (right | top, left | bottom):
            self.setCursor(Qt.SizeBDiagCursor)
        elif edges & (left | right):
            self.setCursor(Qt.SizeHorCursor)
        elif edges & (top | bottom):
            self.setCursor(Qt.SizeVerCursor)
        else:
            self.unsetCursor()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            edges = self._edges_at(event.pos())
            if edges:
                handle = self._window.windowHandle()
                if handle is not None and hasattr(handle, "startSystemResize"):
                    try:
                        if handle.startSystemResize(Qt.Edges(edges)):
                            event.accept()
                            return
                    except Exception:
                        pass
                self._resize_edges = edges
                self._start_geom = QRect(self._window.geometry())
                self._start_pos = event.globalPos()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._resize_edges and self._start_geom is not None:
            delta = event.globalPos() - self._start_pos
            geom = QRect(self._start_geom)
            if self._resize_edges & Qt.LeftEdge:
                geom.setLeft(min(geom.left() + delta.x(), geom.right() - 200))
            if self._resize_edges & Qt.RightEdge:
                geom.setRight(max(geom.right() + delta.x(), geom.left() + 200))
            if self._resize_edges & Qt.TopEdge:
                geom.setTop(min(geom.top() + delta.y(), geom.bottom() - 120))
            if self._resize_edges & Qt.BottomEdge:
                geom.setBottom(max(geom.bottom() + delta.y(), geom.top() + 120))
            self._window.setGeometry(geom)
            event.accept()
            return
        self._update_cursor(self._edges_at(event.pos()))
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._resize_edges = 0
        self._start_geom = None
        super().mouseReleaseEvent(event)

    def leaveEvent(self, event):
        self.unsetCursor()
        super().leaveEvent(event)


class MainWindow(QMainWindow):
    """Android App Manager main window."""

    PAGE_DEVICES = 0
    PAGE_DEVICE = 1
    PAGE_APPS = 2
    PAGE_FILES = 3

    def __init__(self, settings: Optional[AppSettings] = None, parent=None):
        super().__init__(parent)
        self.setObjectName("mainWindow")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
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

        central = WindowRoot(self)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(
            WindowRoot.RESIZE_MARGIN,
            WindowRoot.RESIZE_MARGIN,
            WindowRoot.RESIZE_MARGIN,
            WindowRoot.RESIZE_MARGIN,
        )
        outer.setSpacing(0)
        self.window_frame = QFrame()
        self.window_frame.setObjectName("windowFrame")
        outer.addWidget(self.window_frame)
        self.setCentralWidget(central)

        root = QVBoxLayout(self.window_frame)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        self.header_bar = WindowHeaderBar()
        self.header_bar.setObjectName("headerBar")
        header = QHBoxLayout(self.header_bar)
        header.setContentsMargins(16, 10, 16, 10)
        header.setSpacing(12)

        self.title_label = QLabel(APP_NAME)
        self.title_label.setObjectName("appTitle")
        self.title_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        header.addWidget(self.title_label)
        self.subtitle_label = QLabel()
        self.subtitle_label.setObjectName("appSubtitle")
        self.subtitle_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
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

        controls = QHBoxLayout()
        controls.setSpacing(6)
        self.min_btn = WindowControlButton("minimize")
        self.min_btn.setObjectName("windowButton")
        self.min_btn.clicked.connect(self.showMinimized)
        controls.addWidget(self.min_btn)

        self.max_btn = WindowControlButton("maximize")
        self.max_btn.setObjectName("windowButton")
        self.max_btn.clicked.connect(self.toggle_maximize)
        controls.addWidget(self.max_btn)

        self.close_btn = WindowControlButton("close")
        self.close_btn.setObjectName("windowCloseButton")
        self.close_btn.clicked.connect(self.close)
        controls.addWidget(self.close_btn)
        header.addLayout(controls)

        root.addWidget(self.header_bar)

        self.stack = QStackedWidget()
        self.devices_page = DevicesPage(self.adb, self.strings)
        self.device_page = DevicePage(self.adb, self.strings)
        self.apps_page = AppsPage(self.adb, self.uad_loader, self.strings)
        self.files_page = FilesPage(self.adb, self.strings)

        self.stack.addWidget(self.devices_page)  # PAGE_DEVICES = 0
        self.stack.addWidget(self.device_page)  # PAGE_DEVICE = 1
        self.stack.addWidget(self.apps_page)  # PAGE_APPS = 2
        self.stack.addWidget(self.files_page)  # PAGE_FILES = 3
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
        self.device_page.status.connect(self._set_status)
        for page in (self.apps_page, self.files_page):
            page.back_requested.connect(self._show_hub)
            page.status.connect(self._set_status)
            page.busy.connect(self._set_busy)

        self.status_bar = QFrame()
        self.status_bar.setObjectName("statusBar")
        status_layout = QHBoxLayout(self.status_bar)
        status_layout.setContentsMargins(14, 6, 14, 6)
        status_layout.setSpacing(10)
        self.status_label = QLabel("")
        self.status_label.setObjectName("dimLabel")
        status_layout.addWidget(self.status_label, 1)
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedWidth(220)
        self.progress_bar.setVisible(False)
        status_layout.addWidget(self.progress_bar, 0, Qt.AlignVCenter)
        self.version_label = QLabel(f"v{APP_VERSION}")
        self.version_label.setObjectName("dimLabel")
        self.version_label.setToolTip(APP_NAME)
        status_layout.addWidget(self.version_label, 0, Qt.AlignVCenter)
        root.addWidget(self.status_bar)

    def _apply_window_icon(self) -> None:
        icon = load_app_icon()
        if not icon.isNull():
            self.setWindowIcon(icon)

    # -- theme / language -------------------------------------------------
    def _apply_theme(self) -> None:
        theme = THEMES[self.current_theme]
        set_active_theme(theme)
        app = QApplication.instance()
        if app is not None:
            app.setPalette(build_palette(theme))
            app.setStyleSheet(build_stylesheet(theme))
        for button in (self.min_btn, self.max_btn, self.close_btn):
            button.set_theme(theme)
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
        self.lang_combo.setCurrentIndex(
            self.lang_combo.findData(self.settings.language)
        )
        self.lang_combo.blockSignals(False)

        self._update_window_controls()
        self.devices_page.update_language(s)
        self.device_page.update_language(s)
        self.apps_page.set_language(self.current_lang)
        self.apps_page.update_language(s)
        self.files_page.update_language(s)

    def _update_window_controls(self) -> None:
        if not hasattr(self, "min_btn"):
            return
        s = self.strings
        self.min_btn.setToolTip(s["window_minimize"])
        self.close_btn.setToolTip(s["window_close"])
        if self.isMaximized():
            self.max_btn.set_kind("restore")
            self.max_btn.setToolTip(s["window_restore"])
        else:
            self.max_btn.set_kind("maximize")
            self.max_btn.setToolTip(s["window_maximize"])

    def toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()
        self._update_window_controls()

    def _begin_system_move(self) -> bool:
        handle = self.windowHandle()
        if handle is not None and hasattr(handle, "startSystemMove"):
            try:
                return bool(handle.startSystemMove())
            except Exception:
                return False
        return False

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.WindowStateChange:
            self._update_window_controls()
        super().changeEvent(event)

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

    def _show_hub(self) -> None:
        self.stack.setCurrentIndex(self.PAGE_DEVICE)

    def _show_devices(self) -> None:
        self.device_page.on_leave()
        self.stack.setCurrentIndex(self.PAGE_DEVICES)

    # -- lifecycle --------------------------------------------------------
    def closeEvent(self, event) -> None:
        self.device_page.shutdown()
        self.apps_page.shutdown()
        self.files_page.shutdown()
        self.adb.cleanup()
        super().closeEvent(event)
