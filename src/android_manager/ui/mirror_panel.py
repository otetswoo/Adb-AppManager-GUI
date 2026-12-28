"""Device screen panel: start scrcpy in a separate window and edit options."""

from typing import Optional

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QCheckBox,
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
    SOFTWARE_H264_ENCODER,
    MirrorOptions,
    ScrcpySession,
    auto_quality_for,
    build_scrcpy_command,
    is_encoder_error,
    last_error_line,
    scrcpy_binary,
)
from ..utils.constants import DEFAULT_SCRCPY_BITRATE, DEFAULT_SCRCPY_MAX_SIZE
from ..utils.validators import is_wireless_serial
from .adwaita import AdwaitaComboBox


class MirrorPanel(QFrame):
    """Inline panel on the device page for launching screen mirroring.

    Mirrored video is shown in a separate scrcpy window; the gear button
    expands the mirroring options (collapsed by default).
    """

    status = pyqtSignal(str)

    def __init__(self, adb: AdbController, strings: dict, parent=None):
        super().__init__(parent)
        self.adb = adb
        self.strings = strings
        self.device = ""
        self._device_info = ""
        self._session: Optional[ScrcpySession] = None
        self._active = False
        self._stop_requested = False
        self._session_log = []
        self._software_encoder = False
        self._pending_retry = False
        self.setObjectName("mirrorPanel")
        self._build_ui()
        self._update_buttons()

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
        self.title_label = QLabel(s["hub_mirror_title"])
        self.title_label.setObjectName("cardTitle")
        self.desc_label = QLabel(s["hub_mirror_desc"])
        self.desc_label.setObjectName("cardDesc")
        self.desc_label.setWordWrap(True)
        text_box.addWidget(self.title_label)
        text_box.addWidget(self.desc_label)
        header.addLayout(text_box, 1)

        self.show_btn = QPushButton(s["mirror_btn_show"])
        self.show_btn.setObjectName("primaryButton")
        self.show_btn.clicked.connect(self.start_mirroring)
        header.addWidget(self.show_btn, 0, Qt.AlignVCenter)

        self.stop_btn = QPushButton(s["mirror_btn_stop"])
        self.stop_btn.setObjectName("dangerButton")
        self.stop_btn.clicked.connect(self._on_stop_clicked)
        header.addWidget(self.stop_btn, 0, Qt.AlignVCenter)

        self.options_toggle = QPushButton("⚙")
        self.options_toggle.setObjectName("gearButton")
        self.options_toggle.setCheckable(True)
        self.options_toggle.setChecked(False)
        self.options_toggle.setFixedSize(36, 36)
        self.options_toggle.clicked.connect(self._toggle_options)
        header.addWidget(self.options_toggle, 0, Qt.AlignVCenter)

        root.addLayout(header)

        self.status_label = QLabel("")
        self.status_label.setObjectName("hintLabel")
        self.status_label.setWordWrap(True)
        root.addWidget(self.status_label)

        self.hint_label = QLabel(s["mirror_no_scrcpy"])
        self.hint_label.setObjectName("hintLabel")
        self.hint_label.setWordWrap(True)
        root.addWidget(self.hint_label)

        # Collapsible mirroring options (hidden by default).
        self.options_frame = QWidget()
        options_layout = QVBoxLayout(self.options_frame)
        options_layout.setContentsMargins(0, 4, 0, 0)
        options_layout.setSpacing(8)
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

        self.auto_quality_check = QCheckBox(s["mirror_opt_auto_quality"])
        self.auto_quality_check.setChecked(True)
        self.auto_quality_check.toggled.connect(self._on_auto_quality_toggled)
        grid.addWidget(self.auto_quality_check, 2, 0, 1, 2)

        self.bitrate_label = QLabel(s["mirror_bitrate"])
        grid.addWidget(self.bitrate_label, 3, 0)
        self.bitrate_combo = AdwaitaComboBox()
        for value in ("1M", "2M", "4M", "8M"):
            self.bitrate_combo.addItem(value, value)
        self.bitrate_combo.setCurrentIndex(
            self.bitrate_combo.findData(DEFAULT_SCRCPY_BITRATE)
        )
        grid.addWidget(self.bitrate_combo, 3, 1)

        self.size_label = QLabel(s["mirror_max_size"])
        grid.addWidget(self.size_label, 4, 0)
        self.size_combo = AdwaitaComboBox()
        for value in (480, 720, 1080, 0):
            label = str(value) if value else s["mirror_native_size"]
            self.size_combo.addItem(label, value)
        self.size_combo.setCurrentIndex(
            self.size_combo.findData(DEFAULT_SCRCPY_MAX_SIZE)
        )
        grid.addWidget(self.size_combo, 4, 1)

        self.keyboard_label = QLabel(s["mirror_keyboard_mode_label"])
        grid.addWidget(self.keyboard_label, 5, 0)
        self.keyboard_combo = AdwaitaComboBox()
        self.keyboard_combo.addItem(s["mirror_keyboard_uhid"], "uhid")
        self.keyboard_combo.addItem(s["mirror_keyboard_sdk"], "sdk")
        grid.addWidget(self.keyboard_combo, 5, 1)
        options_layout.addLayout(grid)

        keyboard_buttons = QHBoxLayout()
        keyboard_buttons.setSpacing(8)
        self.keyboard_settings_btn = QPushButton(s["mirror_btn_keyboard_settings"])
        self.keyboard_settings_btn.clicked.connect(self.open_keyboard_settings)
        keyboard_buttons.addWidget(self.keyboard_settings_btn)
        self.switch_layout_btn = QPushButton(s["mirror_btn_switch_layout"])
        self.switch_layout_btn.clicked.connect(self.switch_keyboard_layout)
        keyboard_buttons.addWidget(self.switch_layout_btn)
        keyboard_buttons.addStretch(1)
        options_layout.addLayout(keyboard_buttons)

        self.keyboard_hint = QLabel(s["mirror_keyboard_hint"])
        self.keyboard_hint.setObjectName("hintLabel")
        self.keyboard_hint.setWordWrap(True)
        options_layout.addWidget(self.keyboard_hint)

        self.auto_quality_hint = QLabel("")
        self.auto_quality_hint.setObjectName("hintLabel")
        self.auto_quality_hint.setWordWrap(True)
        options_layout.addWidget(self.auto_quality_hint)
        self.options_frame.setVisible(False)
        root.addWidget(self.options_frame)

    # -- device / localization --------------------------------------------
    def set_device(self, serial: str, info: str) -> None:
        if self._session is not None or self._active:
            self.on_leave()
        self._pending_retry = False
        self._software_encoder = False
        self.device = serial
        self._device_info = info or serial
        self._set_status("")
        self._update_auto_quality_hint()
        self._update_buttons()

    def update_language(self, strings: dict) -> None:
        self.strings = strings
        self.title_label.setText(strings["hub_mirror_title"])
        self.desc_label.setText(strings["hub_mirror_desc"])
        self.options_caption.setText(strings["mirror_options_title"].upper())
        self.options_toggle.setToolTip(strings["mirror_settings_tooltip"])
        self.screen_off_check.setText(strings["mirror_opt_screen_off"])
        self.stay_awake_check.setText(strings["mirror_opt_stay_awake"])
        self.audio_check.setText(strings["mirror_opt_audio"])
        self.touches_check.setText(strings["mirror_opt_touches"])
        self.auto_quality_check.setText(strings["mirror_opt_auto_quality"])
        self.bitrate_label.setText(strings["mirror_bitrate"])
        self.size_label.setText(strings["mirror_max_size"])
        native_index = self.size_combo.findData(0)
        if native_index >= 0:
            self.size_combo.setItemText(native_index, strings["mirror_native_size"])
        self.keyboard_label.setText(strings["mirror_keyboard_mode_label"])
        self.keyboard_combo.setItemText(
            self.keyboard_combo.findData("uhid"), strings["mirror_keyboard_uhid"]
        )
        self.keyboard_combo.setItemText(
            self.keyboard_combo.findData("sdk"), strings["mirror_keyboard_sdk"]
        )
        self.keyboard_settings_btn.setText(strings["mirror_btn_keyboard_settings"])
        self.switch_layout_btn.setText(strings["mirror_btn_switch_layout"])
        self.keyboard_hint.setText(strings["mirror_keyboard_hint"])
        self.show_btn.setText(strings["mirror_btn_show"])
        self.stop_btn.setText(strings["mirror_btn_stop"])
        self.hint_label.setText(strings["mirror_no_scrcpy"])
        self._update_auto_quality_hint()
        if self._active:
            status = (
                strings["mirror_running_software"]
                if self._software_encoder
                else strings["mirror_running_separate"]
            )
            self.status_label.setText(status)
        self._update_buttons()

    # -- state ------------------------------------------------------------
    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)
        if text:
            self.status.emit(text)

    def _set_options_enabled(self, enabled: bool) -> None:
        for widget in (
            self.screen_off_check,
            self.stay_awake_check,
            self.audio_check,
            self.touches_check,
            self.auto_quality_check,
        ):
            widget.setEnabled(enabled)
        manual_quality = enabled and not self.auto_quality_check.isChecked()
        self.bitrate_combo.setEnabled(manual_quality)
        self.size_combo.setEnabled(manual_quality)

    def _on_auto_quality_toggled(self, _checked: bool) -> None:
        idle = not self._active and self._session is None
        self._set_options_enabled(idle)
        self._update_auto_quality_hint()

    def _update_auto_quality_hint(self) -> None:
        auto = self.auto_quality_check.isChecked()
        self.auto_quality_hint.setVisible(auto and bool(self.device))
        if not auto or not self.device:
            self.auto_quality_hint.setText("")
            return
        bitrate, max_size = auto_quality_for(self.device)
        connection = self.strings[
            "badge_wifi" if is_wireless_serial(self.device) else "badge_usb"
        ]
        self.auto_quality_hint.setText(
            self.strings["mirror_auto_quality_hint"].format(
                connection, max_size, bitrate
            )
        )

    def _update_buttons(self) -> None:
        has_scrcpy = scrcpy_binary() is not None
        has_dev = bool(self.device)
        idle = not self._active and self._session is None
        self.show_btn.setVisible(idle)
        self.stop_btn.setVisible(not idle)
        self.show_btn.setEnabled(idle and has_dev and has_scrcpy)
        self.stop_btn.setEnabled(not idle)
        self.hint_label.setVisible(not has_scrcpy)
        self.keyboard_settings_btn.setEnabled(has_dev)
        self.switch_layout_btn.setEnabled(has_dev)
        self._set_options_enabled(idle)
        self.options_toggle.setToolTip(self.strings["mirror_settings_tooltip"])

    def _toggle_options(self) -> None:
        self.options_frame.setVisible(self.options_toggle.isChecked())

    def _window_title(self) -> str:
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
            auto_quality=self.auto_quality_check.isChecked(),
            keyboard_mode=self.keyboard_combo.currentData() or "uhid",
            window_title=self._window_title(),
            video_encoder=(SOFTWARE_H264_ENCODER if self._software_encoder else ""),
        )

    def command_preview(self) -> str:
        """Return the scrcpy command that would be started (for diagnostics)."""
        options = self._collect_options()
        return " ".join(build_scrcpy_command(options, scrcpy_binary() or "scrcpy"))

    # -- keyboard layout helpers ------------------------------------------
    def open_keyboard_settings(self) -> None:
        if not self.device:
            self._set_status(self.strings["mirror_keyboard_no_device"])
            return
        self.adb.run_shell(
            self.device,
            "am",
            "start",
            "-a",
            "android.settings.HARD_KEYBOARD_SETTINGS",
            callback=lambda _out: self._set_status(
                self.strings["mirror_keyboard_settings_opened"]
            ),
            error_callback=lambda msg: self._set_status(
                self.strings["mirror_keyboard_settings_failed"].format(msg)
            ),
        )

    def switch_keyboard_layout(self) -> None:
        if not self.device:
            self._set_status(self.strings["mirror_keyboard_no_device"])
            return
        self.adb.run_shell(
            self.device,
            "input",
            "keycombination",
            "113",
            "62",
            callback=lambda _out: self._set_status(
                self.strings["mirror_keyboard_switch_ok"]
            ),
            error_callback=lambda msg: self._set_status(
                self.strings["mirror_keyboard_switch_failed"].format(msg)
            ),
        )

    # -- starting / stopping ----------------------------------------------
    def start_mirroring(self) -> None:
        if self._active or self._session is not None:
            return
        if not self.device:
            self._set_status(self.strings["mirror_no_device"])
            return
        if scrcpy_binary() is None:
            self._set_status(self.strings["mirror_no_scrcpy"])
            return
        self._start_session()

    def _start_session(self) -> None:
        self._stop_session()
        self._session_log = []
        options = self._collect_options()
        session = ScrcpySession(options, parent=self)
        if hasattr(session, "log"):
            session.log.connect(self._on_session_log)
        session.started_session.connect(self._on_started)
        session.failed.connect(self._on_failed)
        session.finished_session.connect(self._on_finished)
        session.finished.connect(session.deleteLater)
        self._session = session
        self._active = True
        self._stop_requested = False
        self._pending_retry = False
        self._update_buttons()
        self._set_status(self.strings["mirror_starting"])
        session.start()

    def _on_session_log(self, line: str) -> None:
        self._session_log.append(line)
        if len(self._session_log) > 100:
            del self._session_log[:-100]

    def _on_started(self) -> None:
        if self.sender() is not self._session:
            return
        if self._software_encoder:
            self._set_status(self.strings["mirror_running_software"])
        else:
            self._set_status(self.strings["mirror_running_separate"])

    def _on_stop_clicked(self) -> None:
        self._stop_session(announce=True)

    def _stop_session(self, announce: bool = False) -> None:
        session = self._session
        self._session = None
        was_active = self._active
        self._active = False
        self._stop_requested = True
        self._pending_retry = False
        if session is not None:
            if session.isRunning():
                stopped = session.stop_and_wait()
                if not stopped:
                    session.detach()
            if not session.isRunning():
                session.deleteLater()
        self._update_buttons()
        if announce and was_active:
            self._set_status(self.strings["mirror_stopped"])

    def _on_finished(self, code: int) -> None:
        if self.sender() is not self._session:
            return
        self._session = None
        self._active = False
        self._update_buttons()
        if self._stop_requested:
            self._set_status(self.strings["mirror_stopped"])
            return
        if (
            code != 0
            and not self._software_encoder
            and is_encoder_error(self._session_log)
        ):
            self._software_encoder = True
            self._pending_retry = True
            self._set_status(self.strings["mirror_retrying_software"])
            device = self.device
            QTimer.singleShot(200, lambda dev=device: self._retry_with_software(dev))
            return
        detail = last_error_line(self._session_log)
        if code != 0 and detail:
            self._set_status(self.strings["mirror_failed"].format(detail))
        else:
            self._set_status(self.strings["mirror_finished"].format(code))

    def _retry_with_software(self, expected_device: str) -> None:
        if not self._pending_retry:
            return
        self._pending_retry = False
        if self.device != expected_device or self._active or self._session is not None:
            return
        self._start_session()

    def _on_failed(self, message: str) -> None:
        if self.sender() is not self._session:
            return
        self._session = None
        self._active = False
        self._update_buttons()
        if message == "scrcpy not found":
            self._set_status(self.strings["mirror_no_scrcpy"])
        else:
            self._set_status(self.strings["mirror_failed"].format(message))

    def on_leave(self) -> None:
        self._stop_session()

    def shutdown(self) -> None:
        self.on_leave()
