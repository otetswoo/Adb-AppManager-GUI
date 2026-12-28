"""Device camera / webcam panel: camera preview, audio, recording and v4l2 sink."""

from pathlib import Path
from typing import Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..core.adb_controller import AdbController
from ..core.scrcpy_controller import (
    CameraOptions,
    ScrcpySession,
    build_camera_command,
    device_android_version,
    scrcpy_binary,
    scrcpy_supports_v4l2,
    v4l2loopback_devices,
)
from .adwaita import AdwaitaComboBox


class CameraPanel(QFrame):
    """Inline panel on the device page for camera / webcam mode."""

    status = pyqtSignal(str)

    FPS_VALUES = (15, 30, 60)
    RESOLUTIONS = ("", "640x480", "1280x720", "1920x1080")
    ORIENTATIONS = ("auto", 0, 90, 180, 270)

    def __init__(self, adb: AdbController, strings: dict, parent=None):
        super().__init__(parent)
        self.adb = adb
        self.strings = strings
        self.device = ""
        self._device_info = ""
        self._session: Optional[ScrcpySession] = None
        self._active = False
        self._stop_requested = False
        self._options_enabled = True
        self._v4l2_supported = False
        self._v4l2_devices = []
        self._session_log = []
        self.setObjectName("mirrorPanel")
        self._detect_v4l2()
        self._build_ui()
        self._update_buttons()

    # -- capability detection ---------------------------------------------
    def _detect_v4l2(self) -> None:
        scrcpy = scrcpy_binary()
        self._v4l2_supported = bool(scrcpy) and scrcpy_supports_v4l2(scrcpy)
        self._v4l2_devices = v4l2loopback_devices()

    # -- UI ---------------------------------------------------------------
    def _build_ui(self) -> None:
        s = self.strings
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(10)
        text_box = QVBoxLayout()
        text_box.setSpacing(3)
        self.title_label = QLabel(s["hub_camera_title"])
        self.title_label.setObjectName("cardTitle")
        self.desc_label = QLabel(s["hub_camera_desc"])
        self.desc_label.setObjectName("cardDesc")
        self.desc_label.setWordWrap(True)
        text_box.addWidget(self.title_label)
        text_box.addWidget(self.desc_label)
        header.addLayout(text_box, 1)

        self.start_btn = QPushButton(s["camera_btn_start"])
        self.start_btn.setObjectName("primaryButton")
        self.start_btn.clicked.connect(self.start_camera)
        header.addWidget(self.start_btn, 0, Qt.AlignVCenter)

        self.stop_btn = QPushButton(s["camera_btn_stop"])
        self.stop_btn.setObjectName("dangerButton")
        self.stop_btn.clicked.connect(self._on_stop_clicked)
        header.addWidget(self.stop_btn, 0, Qt.AlignVCenter)

        self.options_toggle = QPushButton("⚙")
        self.options_toggle.setObjectName("gearButton")
        self.options_toggle.setCheckable(True)
        self.options_toggle.setChecked(False)
        self.options_toggle.setFixedSize(36, 36)
        self.options_toggle.setToolTip(s["camera_settings_tooltip"])
        self.options_toggle.clicked.connect(self._toggle_options)
        header.addWidget(self.options_toggle, 0, Qt.AlignVCenter)
        root.addLayout(header)

        self.status_label = QLabel("")
        self.status_label.setObjectName("hintLabel")
        self.status_label.setWordWrap(True)
        root.addWidget(self.status_label)

        self.hint_label = QLabel(s["camera_no_scrcpy"])
        self.hint_label.setObjectName("hintLabel")
        self.hint_label.setWordWrap(True)
        root.addWidget(self.hint_label)

        self.options_frame = QWidget()
        options_layout = QVBoxLayout(self.options_frame)
        options_layout.setContentsMargins(0, 4, 0, 0)
        options_layout.setSpacing(8)
        self.options_caption = QLabel(s["camera_options_title"].upper())
        self.options_caption.setObjectName("sectionTitle")
        options_layout.addWidget(self.options_caption)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(8)

        self.facing_label = QLabel(s["camera_facing_label"])
        grid.addWidget(self.facing_label, 0, 0)
        self.facing_combo = AdwaitaComboBox()
        self.facing_combo.addItem(s["camera_facing_back"], "back")
        self.facing_combo.addItem(s["camera_facing_front"], "front")
        grid.addWidget(self.facing_combo, 0, 1)

        self.resolution_label = QLabel(s["camera_resolution_label"])
        grid.addWidget(self.resolution_label, 1, 0)
        self.resolution_combo = AdwaitaComboBox()
        self.resolution_combo.addItem(s["camera_resolution_native"], "")
        for res in self.RESOLUTIONS[1:]:
            self.resolution_combo.addItem(res.replace("x", "×"), res)
        grid.addWidget(self.resolution_combo, 1, 1)

        self.orientation_label = QLabel(s["camera_orientation_label"])
        grid.addWidget(self.orientation_label, 2, 0)
        self.orientation_combo = AdwaitaComboBox()
        for value in self.ORIENTATIONS:
            label = s["camera_orientation_auto"] if value == "auto" else f"{value}°"
            self.orientation_combo.addItem(label, value)
        grid.addWidget(self.orientation_combo, 2, 1)

        self.fps_label = QLabel(s["camera_fps_label"])
        grid.addWidget(self.fps_label, 3, 0)
        self.fps_combo = AdwaitaComboBox()
        for fps in self.FPS_VALUES:
            self.fps_combo.addItem(str(fps), fps)
        self.fps_combo.setCurrentIndex(self.fps_combo.findData(30))
        grid.addWidget(self.fps_combo, 3, 1)

        self.audio_check = QCheckBox(s["camera_audio_label"])
        self.audio_check.setChecked(True)
        self.audio_check.toggled.connect(self._update_dependent_controls)
        grid.addWidget(self.audio_check, 4, 0, 1, 2)

        self.audio_source_combo = AdwaitaComboBox()
        self.audio_source_combo.addItem(s["camera_audio_source_mic"], "mic")
        self.audio_source_combo.addItem(s["camera_audio_source_output"], "output")
        grid.addWidget(self.audio_source_combo, 5, 1)

        self.listen_check = QCheckBox(s["camera_listen_label"])
        self.listen_check.setChecked(True)
        grid.addWidget(self.listen_check, 6, 0, 1, 2)

        self.record_label = QLabel(s["camera_record_label"])
        grid.addWidget(self.record_label, 7, 0)
        record_row = QHBoxLayout()
        record_row.setSpacing(6)
        self.record_edit = QLineEdit()
        self.record_edit.setPlaceholderText(s["camera_record_label"])
        record_row.addWidget(self.record_edit, 1)
        self.record_browse_btn = QPushButton(s["camera_record_browse"])
        self.record_browse_btn.clicked.connect(self._browse_record_file)
        record_row.addWidget(self.record_browse_btn)
        grid.addLayout(record_row, 7, 1)

        self.v4l2_check = QCheckBox(s["camera_v4l2_label"])
        self.v4l2_check.setChecked(self._v4l2_supported and bool(self._v4l2_devices))
        self.v4l2_check.setEnabled(self._v4l2_supported)
        self.v4l2_check.toggled.connect(self._update_dependent_controls)
        self.v4l2_check.toggled.connect(self._update_v4l2_hint)
        grid.addWidget(self.v4l2_check, 8, 0, 1, 2)

        self.v4l2_device_label = QLabel(s["camera_v4l2_device"])
        grid.addWidget(self.v4l2_device_label, 9, 0)
        self.v4l2_edit = QLineEdit()
        self.v4l2_edit.setPlaceholderText("/dev/video2")
        if self._v4l2_devices:
            self.v4l2_edit.setText(self._v4l2_devices[0])
        self.v4l2_edit.textChanged.connect(self._update_v4l2_hint)
        grid.addWidget(self.v4l2_edit, 9, 1)

        options_layout.addLayout(grid)

        self.audio_hint = QLabel(s["camera_audio_hint"])
        self.audio_hint.setObjectName("hintLabel")
        self.audio_hint.setWordWrap(True)
        options_layout.addWidget(self.audio_hint)

        self.v4l2_hint = QLabel("")
        self.v4l2_hint.setObjectName("hintLabel")
        self.v4l2_hint.setWordWrap(True)
        options_layout.addWidget(self.v4l2_hint)

        self.options_frame.setVisible(False)
        root.addWidget(self.options_frame)
        self._update_v4l2_hint()
        self._update_dependent_controls()

    # -- device / localization --------------------------------------------
    def set_device(self, serial: str, info: str) -> None:
        if self._session is not None or self._active:
            self.on_leave()
        self.device = serial
        self._device_info = info or serial
        self._set_status("")
        self._update_buttons()

    def update_language(self, strings: dict) -> None:
        self.strings = strings
        self.title_label.setText(strings["hub_camera_title"])
        self.desc_label.setText(strings["hub_camera_desc"])
        self.options_caption.setText(strings["camera_options_title"].upper())
        self.options_toggle.setToolTip(strings["camera_settings_tooltip"])
        self.facing_label.setText(strings["camera_facing_label"])
        self.facing_combo.setItemText(
            self.facing_combo.findData("back"), strings["camera_facing_back"]
        )
        self.facing_combo.setItemText(
            self.facing_combo.findData("front"), strings["camera_facing_front"]
        )
        self.resolution_label.setText(strings["camera_resolution_label"])
        self.resolution_combo.setItemText(
            self.resolution_combo.findData(""),
            strings["camera_resolution_native"],
        )
        self.orientation_label.setText(strings["camera_orientation_label"])
        self.orientation_combo.setItemText(
            self.orientation_combo.findData("auto"),
            strings["camera_orientation_auto"],
        )
        self.fps_label.setText(strings["camera_fps_label"])
        self.audio_check.setText(strings["camera_audio_label"])
        self.audio_source_combo.setItemText(
            self.audio_source_combo.findData("mic"),
            strings["camera_audio_source_mic"],
        )
        self.audio_source_combo.setItemText(
            self.audio_source_combo.findData("output"),
            strings["camera_audio_source_output"],
        )
        self.listen_check.setText(strings["camera_listen_label"])
        self.audio_hint.setText(strings["camera_audio_hint"])
        self.record_label.setText(strings["camera_record_label"])
        self.record_browse_btn.setText(strings["camera_record_browse"])
        self.record_edit.setPlaceholderText(strings["camera_record_label"])
        self.v4l2_check.setText(strings["camera_v4l2_label"])
        self.v4l2_device_label.setText(strings["camera_v4l2_device"])
        self.start_btn.setText(strings["camera_btn_start"])
        self.stop_btn.setText(strings["camera_btn_stop"])
        self.hint_label.setText(strings["camera_no_scrcpy"])
        self._update_v4l2_hint()
        if self._active:
            self._set_running_status()
        self._update_buttons()

    # -- state ------------------------------------------------------------
    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)
        if text:
            self.status.emit(text)

    def _set_options_enabled(self, enabled: bool) -> None:
        self._options_enabled = enabled
        for widget in (
            self.facing_combo,
            self.resolution_combo,
            self.orientation_combo,
            self.fps_combo,
            self.audio_check,
            self.record_edit,
            self.record_browse_btn,
        ):
            widget.setEnabled(enabled)
        self.v4l2_check.setEnabled(enabled and self._v4l2_supported)
        self._update_dependent_controls()

    def _update_dependent_controls(self) -> None:
        idle = self._options_enabled
        audio_on = self.audio_check.isChecked()
        self.audio_source_combo.setEnabled(idle and audio_on)
        self.listen_check.setEnabled(idle and audio_on)
        self.v4l2_edit.setEnabled(
            idle and self._v4l2_supported and self.v4l2_check.isChecked()
        )
        self._update_v4l2_hint()

    def _update_v4l2_hint(self) -> None:
        if not self._v4l2_supported:
            text = self.strings["camera_v4l2_unsupported"]
        elif not self._v4l2_devices:
            text = self.strings["camera_v4l2_hint"]
        elif self.v4l2_check.isChecked():
            device = self.v4l2_edit.text().strip() or self._v4l2_devices[0]
            text = self.strings["camera_v4l2_ready"].format(device)
        else:
            text = ""
        self.v4l2_hint.setText(text)
        self.v4l2_hint.setVisible(bool(text))

    def _update_buttons(self) -> None:
        has_scrcpy = scrcpy_binary() is not None
        has_dev = bool(self.device)
        idle = not self._active and self._session is None
        self.start_btn.setVisible(idle)
        self.stop_btn.setVisible(not idle)
        self.start_btn.setEnabled(idle and has_dev and has_scrcpy)
        self.stop_btn.setEnabled(not idle)
        self.hint_label.setVisible(not has_scrcpy)
        self._set_options_enabled(idle)
        self.options_toggle.setToolTip(self.strings["camera_settings_tooltip"])

    def _toggle_options(self) -> None:
        self.options_frame.setVisible(self.options_toggle.isChecked())

    def _browse_record_file(self) -> None:
        path, _selected = QFileDialog.getSaveFileName(
            self,
            self.strings["camera_record_dialog_title"],
            self.record_edit.text().strip(),
            self.strings["camera_record_filter"],
        )
        if path:
            self.record_edit.setText(path)

    def _window_title(self) -> str:
        return f"{self.strings['app_title']} - {self.device} (camera)"

    def _v4l2_sink(self) -> str:
        if not self.v4l2_check.isChecked():
            return ""
        return self.v4l2_edit.text().strip() or "/dev/video2"

    def _collect_options(self) -> CameraOptions:
        facing = self.facing_combo.currentData() or "back"
        orientation_data = self.orientation_combo.currentData()
        if orientation_data == "auto":
            # Sensor orientation: back cameras are typically rotated 90°
            # clockwise, front cameras 270°; users can override it manually.
            orientation = 270 if facing == "front" else 90
        else:
            orientation = int(orientation_data)
        return CameraOptions(
            serial=self.device,
            facing=facing,
            resolution=self.resolution_combo.currentData() or "",
            orientation=orientation,
            fps=int(self.fps_combo.currentData() or 30),
            audio=self.audio_check.isChecked(),
            audio_source=self.audio_source_combo.currentData() or "mic",
            audio_playback=self.listen_check.isChecked(),
            record_path=self.record_edit.text().strip(),
            v4l2_sink=self._v4l2_sink(),
            window_title=self._window_title(),
        )

    def command_preview(self) -> str:
        """Return the scrcpy command that would be started (for diagnostics)."""
        options = self._collect_options()
        return " ".join(build_camera_command(options, scrcpy_binary() or "scrcpy"))

    # -- starting / stopping ----------------------------------------------
    def start_camera(self) -> None:
        if self._active or self._session is not None:
            return
        if not self.device:
            self._set_status(self.strings["camera_no_device"])
            return
        if scrcpy_binary() is None:
            self._set_status(self.strings["camera_no_scrcpy"])
            return
        if self.v4l2_check.isChecked():
            if not self._v4l2_supported:
                self._set_status(self.strings["camera_v4l2_unsupported"])
                return
            sink = self._v4l2_sink()
            if not Path(sink).exists():
                self._set_status(self.strings["camera_v4l2_hint"])
                return
        sdk, release = device_android_version(self.device)
        if sdk is not None and sdk < 31:
            self._set_status(
                self.strings["camera_android_too_old"].format(release or sdk)
            )
            return
        self._start_session()

    def _on_session_log(self, line: str) -> None:
        self._session_log.append(line)
        if len(self._session_log) > 100:
            del self._session_log[:-100]

    def _last_error_line(self) -> str:
        for line in reversed(self._session_log):
            text = line.strip()
            lowered = text.lower()
            if text and (
                "error" in lowered or "not supported" in lowered or "failed" in lowered
            ):
                return text
        return ""

    def _start_session(self) -> None:
        self._stop_session()
        self._session_log = []
        options = self._collect_options()
        session = ScrcpySession(
            options, parent=self, command_builder=build_camera_command
        )
        if hasattr(session, "log"):
            session.log.connect(self._on_session_log)
        session.started_session.connect(self._on_started)
        session.failed.connect(self._on_failed)
        session.finished_session.connect(self._on_finished)
        session.finished.connect(session.deleteLater)
        self._session = session
        self._active = True
        self._stop_requested = False
        self._update_buttons()
        self._set_status(self.strings["camera_starting"])
        session.start()

    def _set_running_status(self) -> None:
        session = self._session
        sink = getattr(getattr(session, "options", None), "v4l2_sink", "")
        if sink:
            self._set_status(self.strings["camera_running_webcam"].format(sink))
        else:
            self._set_status(self.strings["camera_running"])

    def _on_started(self) -> None:
        if self.sender() is not self._session:
            return
        self._set_running_status()

    def _on_stop_clicked(self) -> None:
        self._stop_session(announce=True)

    def _stop_session(self, announce: bool = False) -> None:
        session = self._session
        self._session = None
        was_active = self._active
        self._active = False
        self._stop_requested = True
        if session is not None:
            if session.isRunning():
                stopped = session.stop_and_wait()
                if not stopped:
                    session.detach()
            if not session.isRunning():
                session.deleteLater()
        self._update_buttons()
        if announce and was_active:
            self._set_status(self.strings["camera_stopped"])

    def _on_finished(self, code: int) -> None:
        if self.sender() is not self._session:
            return
        self._session = None
        self._active = False
        self._update_buttons()
        if self._stop_requested:
            self._set_status(self.strings["camera_stopped"])
        else:
            detail = self._last_error_line()
            if detail:
                self._set_status(self.strings["camera_failed"].format(detail))
            else:
                self._set_status(self.strings["camera_finished"].format(code))

    def _on_failed(self, message: str) -> None:
        if self.sender() is not self._session:
            return
        self._session = None
        self._active = False
        self._update_buttons()
        if message == "scrcpy not found":
            self._set_status(self.strings["camera_no_scrcpy"])
        else:
            self._set_status(self.strings["camera_failed"].format(message))

    def on_leave(self) -> None:
        self._stop_session()

    def shutdown(self) -> None:
        self.on_leave()
