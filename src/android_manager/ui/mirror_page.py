"""Screen mirroring page: scrcpy inside the main window or as a separate window."""

from typing import Optional

from PyQt5.QtCore import QEvent, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QWindow
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..core.adb_controller import AdbController
from ..core.scrcpy_controller import (
    MirrorOptions,
    ScrcpySession,
    build_scrcpy_command,
    embed_supported,
    find_scrcpy_window,
    scrcpy_binary,
)
from ..core.x11_embed import X11WindowEmbedder
from ..utils.constants import DEFAULT_SCRCPY_BITRATE, DEFAULT_SCRCPY_MAX_SIZE
from .adwaita import AdwaitaComboBox


class MirrorPage(QWidget):
    """Configure and run scrcpy for the selected device.

    Opening the page starts mirroring inside the main window automatically
    (the scrcpy window is embedded into the host area in the lower part of
    the page). Mirroring options are collapsed by default to leave room for
    the screen. A separate scrcpy window remains available as a fallback.
    """

    back_requested = pyqtSignal()
    status = pyqtSignal(str)

    def __init__(self, adb: AdbController, strings: dict, parent=None):
        super().__init__(parent)
        self.adb = adb
        self.strings = strings
        self.device = ""
        self._device_info = ""
        self._session: Optional[ScrcpySession] = None
        self._active = False
        self._mode = ""
        self._container: Optional[QWidget] = None
        self._embedded_window: Optional[QWindow] = None
        self._embedded_win_id = 0
        self._embedder: Optional[X11WindowEmbedder] = None
        self._session_title = ""
        self._stop_requested = False
        self._poll_attempts = 0
        self._embed_ok = embed_supported()
        self._auto_start_pending = False
        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(200)
        self._poll_timer.timeout.connect(self._poll_window)
        self._build_ui()
        self._update_buttons()

    # -- UI ---------------------------------------------------------------
    def _build_ui(self) -> None:
        s = self.strings
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        self.header_bar = QFrame()
        self.header_bar.setObjectName("pageHeader")
        header = QHBoxLayout(self.header_bar)
        header.setContentsMargins(12, 8, 12, 8)
        header.setSpacing(10)
        self.back_btn = QPushButton(s["btn_back_device"])
        self.back_btn.setObjectName("ghostButton")
        self.back_btn.clicked.connect(self._on_back)
        header.addWidget(self.back_btn)
        self.title_label = QLabel(s["mirror_title"])
        self.title_label.setObjectName("pageTitle")
        header.addWidget(self.title_label)
        self.device_label = QLabel("")
        self.device_label.setObjectName("dimLabel")
        header.addWidget(self.device_label)
        header.addStretch(1)
        root.addWidget(self.header_bar)

        # Collapsible options: collapsed by default to free space for the screen.
        self.options_toggle = QPushButton(s["mirror_options_show"])
        self.options_toggle.setObjectName("optionsToggle")
        self.options_toggle.setCheckable(True)
        self.options_toggle.setChecked(False)
        self.options_toggle.clicked.connect(self._toggle_options)
        root.addWidget(self.options_toggle, 0, Qt.AlignLeft)

        self.options_frame = QFrame()
        self.options_frame.setObjectName("infoPanel")
        options_layout = QVBoxLayout(self.options_frame)
        options_layout.setContentsMargins(14, 12, 14, 12)
        options_layout.setSpacing(10)
        self.options_caption = QLabel(s["mirror_options_title"].upper())
        self.options_caption.setObjectName("sectionTitle")
        options_layout.addWidget(self.options_caption)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(8)
        self.screen_off_check = QCheckBox(s["mirror_opt_screen_off"])
        self.stay_awake_check = QCheckBox(s["mirror_opt_stay_awake"])
        self.stay_awake_check.setChecked(True)
        self.audio_check = QCheckBox(s["mirror_opt_audio"])
        self.touches_check = QCheckBox(s["mirror_opt_touches"])
        self.touches_check.setChecked(True)
        grid.addWidget(self.screen_off_check, 0, 0)
        grid.addWidget(self.stay_awake_check, 0, 1)
        grid.addWidget(self.audio_check, 1, 0)
        grid.addWidget(self.touches_check, 1, 1)

        self.bitrate_label = QLabel(s["mirror_bitrate"])
        grid.addWidget(self.bitrate_label, 2, 0)
        self.bitrate_combo = AdwaitaComboBox()
        for value in ("1M", "2M", "4M", "8M"):
            self.bitrate_combo.addItem(value, value)
        self.bitrate_combo.setCurrentIndex(
            self.bitrate_combo.findData(DEFAULT_SCRCPY_BITRATE)
        )
        grid.addWidget(self.bitrate_combo, 2, 1)

        self.size_label = QLabel(s["mirror_max_size"])
        grid.addWidget(self.size_label, 3, 0)
        self.size_combo = AdwaitaComboBox()
        for value in (480, 720, 1080, 0):
            label = str(value) if value else s["mirror_native_size"]
            self.size_combo.addItem(label, value)
        self.size_combo.setCurrentIndex(self.size_combo.findData(DEFAULT_SCRCPY_MAX_SIZE))
        grid.addWidget(self.size_combo, 3, 1)
        options_layout.addLayout(grid)
        self.options_frame.setVisible(False)
        root.addWidget(self.options_frame)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.embed_btn = QPushButton(s["mirror_btn_embed"])
        self.embed_btn.setObjectName("primaryButton")
        self.embed_btn.clicked.connect(self.start_embedded)
        buttons.addWidget(self.embed_btn)
        self.separate_btn = QPushButton(s["mirror_btn_separate"])
        self.separate_btn.clicked.connect(self.start_separate)
        buttons.addWidget(self.separate_btn)
        buttons.addStretch(1)
        self.stop_btn = QPushButton(s["mirror_btn_stop"])
        self.stop_btn.setObjectName("dangerButton")
        self.stop_btn.clicked.connect(self._on_stop_clicked)
        buttons.addWidget(self.stop_btn)
        root.addLayout(buttons)

        self.embed_hint = QLabel(s["mirror_embed_unavailable"])
        self.embed_hint.setObjectName("hintLabel")
        self.embed_hint.setWordWrap(True)
        self.embed_hint.setVisible(not self._embed_ok)
        root.addWidget(self.embed_hint)

        self.host = QFrame()
        self.host.setObjectName("mirrorHost")
        self.host.setMinimumHeight(300)
        self.host_layout = QVBoxLayout(self.host)
        self.host_layout.setContentsMargins(4, 4, 4, 4)
        self.host_layout.setSpacing(0)

        self.placeholder = QWidget()
        placeholder_layout = QVBoxLayout(self.placeholder)
        placeholder_layout.setContentsMargins(20, 20, 20, 20)
        placeholder_layout.setSpacing(6)
        placeholder_layout.addStretch(1)
        self.placeholder_title = QLabel(s["mirror_placeholder_title"])
        self.placeholder_title.setObjectName("cardTitle")
        self.placeholder_title.setAlignment(Qt.AlignCenter)
        self.placeholder_hint = QLabel(s["mirror_placeholder_hint"])
        self.placeholder_hint.setObjectName("hintLabel")
        self.placeholder_hint.setAlignment(Qt.AlignCenter)
        self.placeholder_hint.setWordWrap(True)
        placeholder_layout.addWidget(self.placeholder_title)
        placeholder_layout.addWidget(self.placeholder_hint)
        placeholder_layout.addStretch(1)
        self.host_layout.addWidget(self.placeholder)
        root.addWidget(self.host, 1)

        self.status_label = QLabel("")
        self.status_label.setObjectName("hintLabel")
        self.status_label.setWordWrap(True)
        root.addWidget(self.status_label)

    # -- device / localization --------------------------------------------
    def set_device(self, serial: str, info: str) -> None:
        self.on_leave()
        self.device = serial
        self._device_info = info
        self.device_label.setText(info or serial)
        self.placeholder.setVisible(True)
        self._set_status("")
        self._update_buttons()
        # Start mirroring inside the window as soon as the page is shown.
        self._auto_start_pending = True
        QTimer.singleShot(0, self._auto_start)

    def _auto_start(self) -> None:
        if not self._auto_start_pending:
            return
        self._auto_start_pending = False
        if not self.isVisible():
            return
        if self._embed_ok:
            self.start_embedded()

    def _toggle_options(self) -> None:
        visible = self.options_toggle.isChecked()
        self.options_frame.setVisible(visible)
        self._update_options_toggle_text()

    def _update_options_toggle_text(self) -> None:
        key = "mirror_options_hide" if self.options_toggle.isChecked() else "mirror_options_show"
        self.options_toggle.setText(self.strings[key])

    def update_language(self, strings: dict) -> None:
        self.strings = strings
        self.back_btn.setText(strings["btn_back_device"])
        self.title_label.setText(strings["mirror_title"])
        self.options_caption.setText(strings["mirror_options_title"].upper())
        self._update_options_toggle_text()
        self.screen_off_check.setText(strings["mirror_opt_screen_off"])
        self.stay_awake_check.setText(strings["mirror_opt_stay_awake"])
        self.audio_check.setText(strings["mirror_opt_audio"])
        self.touches_check.setText(strings["mirror_opt_touches"])
        self.bitrate_label.setText(strings["mirror_bitrate"])
        self.size_label.setText(strings["mirror_max_size"])
        native_index = self.size_combo.findData(0)
        if native_index >= 0:
            self.size_combo.setItemText(native_index, strings["mirror_native_size"])
        self.embed_btn.setText(strings["mirror_btn_embed"])
        self.separate_btn.setText(strings["mirror_btn_separate"])
        self.stop_btn.setText(strings["mirror_btn_stop"])
        self.embed_hint.setText(strings["mirror_embed_unavailable"])
        self.placeholder_title.setText(strings["mirror_placeholder_title"])
        self.placeholder_hint.setText(strings["mirror_placeholder_hint"])
        self._update_buttons()

    # -- state ------------------------------------------------------------
    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)
        if text:
            self.status.emit(text)

    def _update_buttons(self) -> None:
        has_scrcpy = scrcpy_binary() is not None
        has_dev = bool(self.device)
        idle = not self._active
        self.embed_btn.setEnabled(idle and has_dev and has_scrcpy and self._embed_ok)
        self.separate_btn.setEnabled(idle and has_dev and has_scrcpy)
        self.stop_btn.setEnabled(not idle)
        self.embed_hint.setVisible(not self._embed_ok)

    def _window_title(self) -> str:
        # ASCII title: easier to match with xdotool/wmctrl if needed.
        return f"{self.strings['app_title']} - {self.device}"

    def _collect_options(self) -> MirrorOptions:
        return MirrorOptions(
            serial=self.device,
            turn_screen_off=self.screen_off_check.isChecked(),
            stay_awake=self.stay_awake_check.isChecked(),
            audio_playback=self.audio_check.isChecked(),
            show_touches=self.touches_check.isChecked(),
            video_bitrate=self.bitrate_combo.currentData(),
            max_size=self.size_combo.currentData(),
            window_title=self._window_title(),
        )

    def command_preview(self, mode: str = "separate") -> str:
        """Return the scrcpy command that would be started (for diagnostics)."""
        options = self._collect_options()
        return " ".join(build_scrcpy_command(options, scrcpy_binary() or "scrcpy"))

    # -- starting ---------------------------------------------------------
    def start_embedded(self) -> None:
        if not self.device:
            self._set_status(self.strings["mirror_no_device"])
            return
        if scrcpy_binary() is None:
            self._set_status(self.strings["mirror_no_scrcpy"])
            return
        if not self._embed_ok:
            self._set_status(self.strings["mirror_embed_unavailable"])
            return
        self._start_session("embed")

    def start_separate(self) -> None:
        if not self.device:
            self._set_status(self.strings["mirror_no_device"])
            return
        if scrcpy_binary() is None:
            self._set_status(self.strings["mirror_no_scrcpy"])
            return
        self._start_session("separate")

    def _start_session(self, mode: str) -> None:
        self._stop_session()
        self._mode = mode
        options = self._collect_options()
        self._session_title = options.window_title
        session = ScrcpySession(options, parent=self)
        session.started_session.connect(self._on_started)
        session.failed.connect(self._on_failed)
        session.finished_session.connect(self._on_finished)
        session.finished.connect(session.deleteLater)
        self._session = session
        self._active = True
        self._stop_requested = False
        self._poll_attempts = 0
        self._update_buttons()
        self._set_status("…")
        session.start()

    def _on_started(self) -> None:
        if self.sender() is not self._session:
            return
        if self._mode == "embed":
            self._set_status(self.strings["mirror_embedding"])
            self._poll_attempts = 0
            self._poll_timer.start()
        else:
            self._set_status(self.strings["mirror_running_separate"])

    def _poll_window(self) -> None:
        self._poll_attempts += 1
        if self._poll_attempts > 50:
            self._poll_timer.stop()
            self._set_status(self.strings["mirror_embed_failed"])
            return
        pid = self._session.pid if self._session is not None else 0
        win_id = find_scrcpy_window(self._session_title, pid or 0)
        if not win_id:
            return
        self._poll_timer.stop()
        if self._embed_window(win_id):
            self._set_status(self.strings["mirror_running_embedded"])

    def _embed_window(self, win_id: int) -> bool:
        """Embed the scrcpy window into the host area.

        On GNOME Wayland/XWayland the scrcpy top-level window is managed by
        mutter. ``createWindowContainer`` alone does not keep it in the
        container (the window manager re-frames it), so the window is
        detached from the WM via override-redirect and reparented into the
        Qt container's X11 window explicitly.
        """
        embedder = X11WindowEmbedder()
        container = None
        try:
            if not embedder.available:
                raise RuntimeError("X11 display is not available")
            if not embedder.detach_from_wm(win_id):
                raise RuntimeError("cannot detach scrcpy window from WM")
            window = QWindow.fromWinId(win_id)
            if window is None:
                raise RuntimeError("fromWinId failed")
            container = QWidget.createWindowContainer(window, self.host)
            if container is None:
                raise RuntimeError("createWindowContainer failed")
            container.setMinimumSize(320, 240)
            self.placeholder.setVisible(False)
            self.host_layout.addWidget(container)
            container.installEventFilter(self)
            self._container = container
            self._embedded_window = window
            self._embedded_win_id = int(win_id)
            self._embedder = embedder
            container_win = int(container.winId())
            if not embedder.reparent(win_id, container_win):
                raise RuntimeError("cannot reparent scrcpy window")
            self._sync_embedded_geometry()
            embedder.map_window(win_id)
            QTimer.singleShot(0, self._sync_embedded_geometry)
            return True
        except Exception:
            if container is not None:
                container.removeEventFilter(self)
                self.host_layout.removeWidget(container)
                container.setParent(None)
                container.deleteLater()
            self._container = None
            self._embedded_window = None
            self._embedded_win_id = 0
            if self._embedder is embedder:
                self._embedder = None
            embedder.close()
            self.placeholder.setVisible(True)
            self._set_status(self.strings["mirror_embed_failed"])
            return False

    def eventFilter(self, obj, event) -> bool:
        if obj is self._container and event.type() == QEvent.Resize:
            self._sync_embedded_geometry()
            QTimer.singleShot(0, self._sync_embedded_geometry)
        return super().eventFilter(obj, event)

    def _sync_embedded_geometry(self) -> None:
        """Keep the embedded scrcpy window filling the Qt container."""
        container = self._container
        embedder = self._embedder
        if container is None or not self._embedded_win_id or embedder is None:
            return
        if not embedder.available:
            return
        embedder.move_resize(
            self._embedded_win_id,
            max(1, container.width()),
            max(1, container.height()),
        )

    # -- stopping ---------------------------------------------------------
    def _on_stop_clicked(self) -> None:
        self._stop_session(announce=True)

    def _stop_session(self, announce: bool = False) -> None:
        self._poll_timer.stop()
        session = self._session
        self._session = None
        was_active = self._active
        self._active = False
        self._stop_requested = True
        if session is not None:
            if session.isRunning():
                session.stop()
                session.wait(1500)
            if not session.isRunning():
                session.deleteLater()
        self._cleanup_container()
        self._update_buttons()
        if announce and was_active:
            self._set_status(self.strings["mirror_stopped"])

    def _cleanup_container(self) -> None:
        if self._container is not None:
            self._container.removeEventFilter(self)
            self.host_layout.removeWidget(self._container)
            self._container.setParent(None)
            self._container.deleteLater()
            self._container = None
            self._embedded_window = None
        if self._embedder is not None:
            self._embedder.close()
            self._embedder = None
        self._embedded_win_id = 0
        self.placeholder.setVisible(True)

    def _on_finished(self, code: int) -> None:
        if self.sender() is not self._session:
            return
        self._session = None
        self._active = False
        self._cleanup_container()
        self._update_buttons()
        if self._stop_requested:
            self._set_status(self.strings["mirror_stopped"])
        else:
            self._set_status(self.strings["mirror_finished"].format(code))

    def _on_failed(self, message: str) -> None:
        if self.sender() is not self._session:
            return
        self._session = None
        self._active = False
        self._cleanup_container()
        self._update_buttons()
        if message == "scrcpy not found":
            self._set_status(self.strings["mirror_no_scrcpy"])
        else:
            self._set_status(self.strings["mirror_failed"].format(message))

    def on_leave(self) -> None:
        self._auto_start_pending = False
        self._stop_session()

    def _on_back(self) -> None:
        self.on_leave()
        self.back_requested.emit()

    def shutdown(self) -> None:
        self.on_leave()
