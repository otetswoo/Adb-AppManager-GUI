"""Device hub page: mirroring panel and navigation to apps and files."""

from typing import Dict

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..core.adb_controller import AdbController
from .camera_panel import CameraPanel
from .mirror_panel import MirrorPanel


class ModeCard(QFrame):
    """Clickable card representing a device section."""

    clicked = pyqtSignal(str)

    def __init__(self, mode: str, title: str, description: str, parent=None):
        super().__init__(parent)
        self.mode = mode
        self.setObjectName("modeCard")
        self.setAttribute(Qt.WA_Hover, True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(150)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(8)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("cardTitle")
        self.desc_label = QLabel(description)
        self.desc_label.setObjectName("cardDesc")
        self.desc_label.setWordWrap(True)
        self.desc_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        layout.addWidget(self.title_label)
        layout.addWidget(self.desc_label)
        layout.addStretch(1)

    def update_texts(self, title: str, description: str) -> None:
        self.title_label.setText(title)
        self.desc_label.setText(description)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.mode)
        super().mouseReleaseEvent(event)


class DevicePage(QWidget):
    """Page shown after choosing a device: mirroring panel and two sections."""

    back_requested = pyqtSignal()
    mode_selected = pyqtSignal(str)
    status = pyqtSignal(str)

    MODES = ("apps", "files")

    def __init__(self, adb: AdbController, strings: dict, parent=None):
        super().__init__(parent)
        self.adb = adb
        self.strings = strings
        self.serial = ""
        self._device_info = ""
        self._build_ui()

    def _build_ui(self) -> None:
        s = self.strings
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        self.header_bar = QFrame()
        self.header_bar.setObjectName("pageHeader")
        header = QHBoxLayout(self.header_bar)
        header.setContentsMargins(12, 8, 12, 8)
        self.back_btn = QPushButton(s["btn_back_devices"])
        self.back_btn.setObjectName("ghostButton")
        self.back_btn.clicked.connect(self.back_requested.emit)
        header.addWidget(self.back_btn)
        header.addStretch(1)
        root.addWidget(self.header_bar)

        self.title_label = QLabel(s["device_card_unknown"])
        self.title_label.setObjectName("pageTitle")
        self.subtitle_label = QLabel("")
        self.subtitle_label.setObjectName("mono")
        self.hint_label = QLabel(s["hub_subtitle"])
        self.hint_label.setObjectName("hintLabel")
        root.addWidget(self.title_label)
        root.addWidget(self.subtitle_label)
        root.addWidget(self.hint_label)

        self.mirror_panel = MirrorPanel(self.adb, self.strings, self)
        self.mirror_panel.status.connect(self.status.emit)
        root.addWidget(self.mirror_panel)

        self.camera_panel = CameraPanel(self.adb, self.strings, self)
        self.camera_panel.status.connect(self.status.emit)
        root.addWidget(self.camera_panel)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)
        self.cards: Dict[str, ModeCard] = {}
        for mode, title_key, desc_key in (
            ("apps", "hub_apps_title", "hub_apps_desc"),
            ("files", "hub_files_title", "hub_files_desc"),
        ):
            card = ModeCard(mode, s[title_key], s[desc_key], self)
            card.clicked.connect(self.mode_selected.emit)
            self.cards[mode] = card
            cards_row.addWidget(card, 1)
        root.addLayout(cards_row)
        root.addStretch(1)

    def set_device(self, serial: str, info: str) -> None:
        self.serial = serial
        self._device_info = info
        self.title_label.setText(info or self.strings["device_card_unknown"])
        self.subtitle_label.setText(serial)
        self.mirror_panel.set_device(serial, info or serial)
        self.camera_panel.set_device(serial, info or serial)

    def update_language(self, strings: dict) -> None:
        self.strings = strings
        self.back_btn.setText(strings["btn_back_devices"])
        self.hint_label.setText(strings["hub_subtitle"])
        self.cards["apps"].update_texts(
            strings["hub_apps_title"], strings["hub_apps_desc"]
        )
        self.cards["files"].update_texts(
            strings["hub_files_title"], strings["hub_files_desc"]
        )
        self.mirror_panel.update_language(strings)
        self.camera_panel.update_language(strings)
        if self.serial:
            self.title_label.setText(
                self._device_info or strings["device_card_unknown"]
            )
        else:
            self.title_label.setText(strings["device_card_unknown"])

    def on_leave(self) -> None:
        """Stop mirroring/camera when leaving this device (devices list, exit)."""
        self.mirror_panel.on_leave()
        self.camera_panel.on_leave()

    def shutdown(self) -> None:
        self.mirror_panel.shutdown()
        self.camera_panel.shutdown()
