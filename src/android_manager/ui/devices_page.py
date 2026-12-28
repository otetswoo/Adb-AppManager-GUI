"""Home screen: the list of devices available for control."""

from typing import Dict, List

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..core.adb_controller import AdbController
from ..core.adb_parser import parse_devices, parse_getprop
from ..utils.validators import is_wireless_serial, validate_wifi_address


def format_device_info(props: dict, unknown: str) -> str:
    """Compose a human-readable device summary from ``getprop`` values."""
    model = (props.get("ro.product.model") or "").strip()
    brand = (props.get("ro.product.brand") or "").strip()
    version = (props.get("ro.build.version.release") or "").strip()
    parts = []
    if brand and model and brand.lower() not in model.lower():
        parts.append(f"{brand} {model}")
    elif model:
        parts.append(model)
    elif brand:
        parts.append(brand)
    if version:
        parts.append(f"Android {version}")
    return " · ".join(parts) or unknown


class DeviceCard(QFrame):
    """Clickable card representing one connected device."""

    clicked = pyqtSignal(str)

    def __init__(self, serial: str, strings: dict, parent=None):
        super().__init__(parent)
        self.serial = serial
        self.setObjectName("deviceCard")
        self.setAttribute(Qt.WA_Hover, True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(84)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(14)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(3)
        self.title_label = QLabel(strings["device_card_unknown"])
        self.title_label.setObjectName("cardTitle")
        self.subtitle_label = QLabel(serial)
        self.subtitle_label.setObjectName("mono")
        text_layout.addWidget(self.title_label)
        text_layout.addWidget(self.subtitle_label)
        layout.addLayout(text_layout, 1)

        self.badge = QFrame()
        self.badge.setObjectName("badge")
        badge_layout = QHBoxLayout(self.badge)
        badge_layout.setContentsMargins(10, 3, 10, 3)
        self.badge_label = QLabel()
        self.badge_label.setObjectName("badgeText")
        self._apply_badge(strings)
        badge_layout.addWidget(self.badge_label)
        layout.addWidget(self.badge)

        self.open_label = QLabel(strings["device_open_hint"] + "  →")
        self.open_label.setObjectName("dimLabel")
        layout.addWidget(self.open_label)

    def _apply_badge(self, strings: dict) -> None:
        wireless = is_wireless_serial(self.serial)
        key = "badge_wifi" if wireless else "badge_usb"
        self.badge_label.setText(strings.get(key, key))

    def update_language(self, strings: dict) -> None:
        self._apply_badge(strings)
        if self.title_label.text() in (self._unknown("ru"), self._unknown("en")):
            self.title_label.setText(strings["device_card_unknown"])
        self.open_label.setText(strings["device_open_hint"] + "  →")

    @staticmethod
    def _unknown(lang: str) -> str:
        from ..utils.i18n import STRINGS

        return STRINGS.get(lang, {}).get("device_card_unknown", "")

    def set_info(self, info: str) -> None:
        if info:
            self.title_label.setText(info)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.serial)
        super().mouseReleaseEvent(event)


class DiscoveredDeviceRow(QFrame):
    """Clickable discovered-device row with an explicit Connect button."""

    connect_requested = pyqtSignal(str)

    def __init__(self, address: str, name: str, strings: dict, parent=None):
        super().__init__(parent)
        self.address = address
        self.setObjectName("discoveredRow")
        self.setCursor(Qt.PointingHandCursor)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(10)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(1)
        if name:
            self.name_label = QLabel(name)
            self.name_label.setObjectName("cardTitle")
            self.address_label = QLabel(address)
            self.address_label.setObjectName("mono")
            text_layout.addWidget(self.name_label)
            text_layout.addWidget(self.address_label)
        else:
            self.name_label = QLabel(address)
            self.name_label.setObjectName("mono")
            self.address_label = None
            text_layout.addWidget(self.name_label)
        layout.addLayout(text_layout, 1)

        self.connect_btn = QPushButton(strings["btn_connect"])
        self.connect_btn.setObjectName("ghostButton")
        self.connect_btn.clicked.connect(
            lambda: self.connect_requested.emit(self.address)
        )
        layout.addWidget(self.connect_btn, 0, Qt.AlignVCenter)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.connect_requested.emit(self.address)
        super().mouseReleaseEvent(event)


class DevicesPage(QWidget):
    """Home page listing devices with refresh and Wi-Fi connect."""

    device_opened = pyqtSignal(str)
    status = pyqtSignal(str)
    busy = pyqtSignal(bool)

    def __init__(self, adb: AdbController, strings: dict, parent=None):
        super().__init__(parent)
        self.adb = adb
        self.strings = strings
        self._devices: List[str] = []
        self._cards: Dict[str, DeviceCard] = {}
        self._info: Dict[str, str] = {}
        self._props: Dict[str, dict] = {}
        self._discovered: List[dict] = []
        self._discovering = False
        self._build_ui()

    def _build_ui(self) -> None:
        s = self.strings
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        heading = QHBoxLayout()
        heading.setSpacing(10)
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        self.title_label = QLabel(s["home_title"])
        self.title_label.setObjectName("pageTitle")
        self.subtitle_label = QLabel(s["home_subtitle"])
        self.subtitle_label.setObjectName("hintLabel")
        self.subtitle_label.setWordWrap(True)
        title_box.addWidget(self.title_label)
        title_box.addWidget(self.subtitle_label)
        heading.addLayout(title_box, 1)

        self.refresh_btn = QPushButton(s["btn_refresh_devices"])
        self.refresh_btn.setObjectName("primaryButton")
        self.refresh_btn.clicked.connect(self.refresh)
        heading.addWidget(self.refresh_btn, 0, Qt.AlignTop)
        root.addLayout(heading)

        # Wi-Fi connect bar
        self.wifi_bar = QFrame()
        self.wifi_bar.setObjectName("pathBar")
        wifi_layout = QHBoxLayout(self.wifi_bar)
        wifi_layout.setContentsMargins(12, 8, 12, 8)
        wifi_layout.setSpacing(8)
        self.wifi_label = QLabel(s["wifi_label"])
        wifi_layout.addWidget(self.wifi_label)
        self.wifi_input = QLineEdit()
        self.wifi_input.setPlaceholderText(s["wifi_connect_ph"])
        self.wifi_input.returnPressed.connect(self._connect_wifi)
        wifi_layout.addWidget(self.wifi_input, 1)
        self.discover_btn = QPushButton(s["btn_discover_devices"])
        self.discover_btn.setObjectName("ghostButton")
        self.discover_btn.setToolTip(s["discover_tip"])
        self.discover_btn.clicked.connect(self._discover_wifi)
        wifi_layout.addWidget(self.discover_btn)
        self.connect_btn = QPushButton(s["btn_connect"])
        self.connect_btn.clicked.connect(self._connect_wifi)
        wifi_layout.addWidget(self.connect_btn)
        root.addWidget(self.wifi_bar)

        self.discovered_frame = QFrame()
        self.discovered_frame.setObjectName("infoPanel")
        self.discovered_frame.setVisible(False)
        discovered_layout = QVBoxLayout(self.discovered_frame)
        discovered_layout.setContentsMargins(14, 10, 14, 10)
        discovered_layout.setSpacing(6)
        self.discovered_label = QLabel(s["discover_title"])
        self.discovered_label.setObjectName("sectionTitle")
        discovered_layout.addWidget(self.discovered_label)
        self.discovered_list = QWidget()
        self.discovered_list.setStyleSheet("background: transparent;")
        self.discovered_layout = QVBoxLayout(self.discovered_list)
        self.discovered_layout.setContentsMargins(0, 0, 0, 0)
        self.discovered_layout.setSpacing(6)
        discovered_layout.addWidget(self.discovered_list)
        root.addWidget(self.discovered_frame)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.list_container = QWidget()
        self.list_container.setStyleSheet("background: transparent;")
        self.cards_layout = QVBoxLayout(self.list_container)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.cards_layout.setSpacing(10)
        self.scroll_area.setWidget(self.list_container)
        root.addWidget(self.scroll_area, 1)

        self.empty_frame = QFrame()
        self.empty_frame.setObjectName("emptyState")
        empty_layout = QVBoxLayout(self.empty_frame)
        empty_layout.setContentsMargins(28, 36, 28, 36)
        empty_layout.setSpacing(8)
        self.empty_title = QLabel(s["no_devices_title"])
        self.empty_title.setObjectName("cardTitle")
        self.empty_title.setAlignment(Qt.AlignCenter)
        self.empty_hint = QLabel(s["no_devices_hint"])
        self.empty_hint.setObjectName("hintLabel")
        self.empty_hint.setAlignment(Qt.AlignCenter)
        self.empty_hint.setWordWrap(True)
        empty_layout.addWidget(self.empty_title)
        empty_layout.addWidget(self.empty_hint)
        root.addWidget(self.empty_frame)

        self.usb_hint_frame = QFrame()
        self.usb_hint_frame.setObjectName("infoPanel")
        usb_layout = QVBoxLayout(self.usb_hint_frame)
        usb_layout.setContentsMargins(14, 10, 14, 10)
        usb_layout.setSpacing(3)
        self.usb_hint_title = QLabel(s["home_usb_hint_title"])
        self.usb_hint_title.setObjectName("sectionTitle")
        self.usb_hint_label = QLabel(s["home_usb_hint"])
        self.usb_hint_label.setObjectName("hintLabel")
        self.usb_hint_label.setWordWrap(True)
        usb_layout.addWidget(self.usb_hint_title)
        usb_layout.addWidget(self.usb_hint_label)
        root.addWidget(self.usb_hint_frame)

        self._rebuild_cards()

    # -- data -------------------------------------------------------------
    @property
    def devices(self) -> List[str]:
        return list(self._devices)

    @property
    def cards(self) -> Dict[str, DeviceCard]:
        return self._cards

    def get_info(self, serial: str) -> str:
        return self._info.get(serial, "")

    def get_props(self, serial: str) -> dict:
        return self._props.get(serial, {})

    def refresh(self) -> None:
        s = self.strings
        if not self.adb.adb_available():
            self._devices = []
            self._rebuild_cards()
            self.status.emit(s["err_adb_missing"])
            self.busy.emit(False)
            return
        self.busy.emit(True)
        self.status.emit(s["devices_scanning"])
        self.adb.get_devices(
            callback=self._handle_devices,
            error_callback=self._handle_error,
        )

    def _handle_devices(self, output: str) -> None:
        s = self.strings
        self._devices = parse_devices(output)
        self.busy.emit(False)
        self._rebuild_cards()
        if self._devices:
            self.status.emit(s["devices_loaded"].format(len(self._devices)))
        else:
            self.status.emit(s["no_devices_title"])
        for serial in self._devices:
            self.adb.get_device_properties(
                serial,
                callback=lambda out, dev=serial: self._handle_props(dev, out),
                error_callback=lambda _err, dev=serial: None,
            )

    def _handle_props(self, serial: str, output: str) -> None:
        props = parse_getprop(output or "")
        if not props:
            return
        self._props[serial] = props
        info = format_device_info(props, self.strings["device_card_unknown"])
        self._info[serial] = info
        card = self._cards.get(serial)
        if card is not None:
            card.set_info(info)

    def _handle_error(self, message: str) -> None:
        self.busy.emit(False)
        self.status.emit(self.strings["err_cmd"].format(message))

    def _rebuild_cards(self) -> None:
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._cards.clear()

        if self._devices:
            self.empty_frame.setVisible(False)
            for serial in self._devices:
                card = DeviceCard(serial, self.strings, self.list_container)
                card.clicked.connect(self.device_opened.emit)
                if serial in self._info:
                    card.set_info(self._info[serial])
                self._cards[serial] = card
                self.cards_layout.addWidget(card)
            self.cards_layout.addStretch(1)
        else:
            self.scroll_area.setVisible(False)
            self.empty_frame.setVisible(True)
            return
        self.scroll_area.setVisible(True)

    # -- Wi-Fi discovery --------------------------------------------------
    def _discover_wifi(self) -> None:
        s = self.strings
        if not self.adb.adb_available():
            self.status.emit(s["err_adb_missing"])
            return
        if self._discovering:
            return
        self._discovering = True
        self.discover_btn.setEnabled(False)
        self._discovered = []
        self._rebuild_discovered()
        self.busy.emit(True)
        self.status.emit(s["discover_scanning"])
        self.adb.discover_wifi_devices(
            callback=self._on_discovered,
            error_callback=self._on_discover_error,
        )

    def _on_discovered(self, devices: list) -> None:
        self._discovering = False
        self.discover_btn.setEnabled(True)
        self.busy.emit(False)
        normalized: List[dict] = []
        for item in devices or []:
            if isinstance(item, str):
                normalized.append({"address": item, "name": ""})
            elif isinstance(item, dict):
                address = str(item.get("address") or "").strip()
                if address:
                    normalized.append(
                        {"address": address, "name": str(item.get("name") or "")}
                    )
            else:
                address = str(getattr(item, "address", "") or "").strip()
                if address:
                    normalized.append(
                        {
                            "address": address,
                            "name": str(getattr(item, "name", "") or ""),
                        }
                    )
        self._discovered = normalized
        self._rebuild_discovered()
        if self._discovered:
            self.status.emit(
                self.strings["discover_found"].format(len(self._discovered))
            )
        else:
            self.status.emit(self.strings["discover_none"])

    def _on_discover_error(self, message: str) -> None:
        self._discovering = False
        self.discover_btn.setEnabled(True)
        self.busy.emit(False)
        self.status.emit(self.strings["discover_failed"].format(message))

    def _rebuild_discovered(self) -> None:
        while self.discovered_layout.count():
            item = self.discovered_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        if not self._discovered:
            self.discovered_frame.setVisible(False)
            return
        for item in self._discovered:
            address = str(item.get("address") or "")
            name = str(item.get("name") or "")
            row = DiscoveredDeviceRow(address, name, self.strings)
            row.connect_requested.connect(self._connect_discovered)
            self.discovered_layout.addWidget(row)
        self.discovered_frame.setVisible(True)

    def _connect_discovered(self, address: str) -> None:
        self.wifi_input.setText(address)
        self._connect_wifi()

    # -- Wi-Fi connect ----------------------------------------------------
    def _connect_wifi(self) -> None:
        s = self.strings
        address = self.wifi_input.text().strip()
        if not validate_wifi_address(address):
            self.status.emit(s["wifi_connect_fail"].format(address))
            return
        self.busy.emit(True)
        self.status.emit(s["wifi_connecting"].format(address))
        self.adb.connect_wifi(
            address,
            callback=lambda out: self._on_wifi_connected(address, out),
            error_callback=self._on_wifi_error,
        )

    def _on_wifi_connected(self, address: str, output: str) -> None:
        self.busy.emit(False)
        lowered = (output or "").lower()
        if "connected to" in lowered or "already connected" in lowered:
            self.status.emit(self.strings["wifi_connect_ok"].format(address))
            self.wifi_input.clear()
            self._discovered = []
            self._rebuild_discovered()
            self.refresh()
        else:
            self.status.emit(
                self.strings["wifi_connect_fail"].format(output or address)
            )

    def _on_wifi_error(self, message: str) -> None:
        self.busy.emit(False)
        self.status.emit(self.strings["wifi_connect_fail"].format(message))

    # -- localization -----------------------------------------------------
    def update_language(self, strings: dict) -> None:
        self.strings = strings
        self.title_label.setText(strings["home_title"])
        self.subtitle_label.setText(strings["home_subtitle"])
        self.refresh_btn.setText(strings["btn_refresh_devices"])
        self.wifi_label.setText(strings["wifi_label"])
        self.wifi_input.setPlaceholderText(strings["wifi_connect_ph"])
        self.discover_btn.setText(strings["btn_discover_devices"])
        self.discover_btn.setToolTip(strings["discover_tip"])
        self.discovered_label.setText(strings["discover_title"])
        self.connect_btn.setText(strings["btn_connect"])
        self.empty_title.setText(strings["no_devices_title"])
        self.empty_hint.setText(strings["no_devices_hint"])
        self.usb_hint_title.setText(strings["home_usb_hint_title"])
        self.usb_hint_label.setText(strings["home_usb_hint"])
        for card in self._cards.values():
            card.update_language(strings)
