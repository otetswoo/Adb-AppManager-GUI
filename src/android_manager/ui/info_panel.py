"""Right-hand details panel for the selected package."""

from typing import Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..core.adb_controller import PackageInfo
from ..utils.constants import STATUS_DISABLED, TYPE_SYSTEM


class InfoPanel(QFrame):
    """Shows metadata and UAD notes for the selected package."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("infoPanel")
        self.setMinimumWidth(320)
        self.setMaximumWidth(420)
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        self.hint_label = QLabel()
        self.hint_label.setObjectName("hintLabel")
        self.hint_label.setWordWrap(True)
        self.hint_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        layout.addWidget(self.hint_label)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("QScrollArea { background: transparent; }")
        layout.addWidget(self.scroll_area, 1)

        self.content = QWidget()
        self.content.setStyleSheet("background: transparent;")
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(8)

        self.title_label = QLabel()
        self.title_label.setObjectName("infoTitle")
        self.title_label.setWordWrap(True)
        self.title_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.content_layout.addWidget(self.title_label)

        self.package_label = QLabel()
        self.package_label.setObjectName("mono")
        self.package_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.package_label.setWordWrap(True)
        self.package_label.setVisible(False)
        self.content_layout.addWidget(self.package_label)

        badges = QHBoxLayout()
        badges.setSpacing(6)
        self.status_badge = QLabel()
        self.status_badge.setObjectName("statusBadge")
        self.type_badge = QLabel()
        self.type_badge.setObjectName("typeBadge")
        badges.addWidget(self.status_badge)
        badges.addWidget(self.type_badge)
        badges.addStretch(1)
        self.content_layout.addLayout(badges)

        self.path_caption = QLabel()
        self.path_caption.setObjectName("sectionTitle")
        self.content_layout.addWidget(self.path_caption)
        self.path_label = QLabel()
        self.path_label.setObjectName("dimLabel")
        self.path_label.setWordWrap(True)
        self.path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.content_layout.addWidget(self.path_label)

        self.uad_caption = QLabel()
        self.uad_caption.setObjectName("sectionTitle")
        self.content_layout.addWidget(self.uad_caption)

        self.uad_meta_label = QLabel()
        self.uad_meta_label.setWordWrap(True)
        self.uad_meta_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.content_layout.addWidget(self.uad_meta_label)

        self.description_caption = QLabel()
        self.description_caption.setObjectName("sectionTitle")
        self.content_layout.addWidget(self.description_caption)
        self.description_label = QLabel()
        self.description_label.setObjectName("dimLabel")
        self.description_label.setWordWrap(True)
        self.description_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.description_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.content_layout.addWidget(self.description_label)

        self.content_layout.addStretch(1)
        self.scroll_area.setWidget(self.content)
        self.scroll_area.setVisible(False)

    def update_language(self, strings: dict) -> None:
        self.hint_label.setText(strings.get("info_hint", ""))
        self.path_caption.setText(strings.get("info_path", "Path").upper())
        self.uad_caption.setText(strings.get("info_uad_list", "UAD list").upper())
        self.description_caption.setText(
            strings.get("info_uad_description", "Description").upper()
        )
        if not self.scroll_area.isVisible():
            self.hint_label.setText(strings.get("info_hint", ""))

    def clear(self) -> None:
        self.scroll_area.setVisible(False)
        self.hint_label.setVisible(True)

    def show_package(
        self,
        package: PackageInfo,
        uad_info: Optional[dict],
        strings: dict,
    ) -> None:
        """Fill the panel with data of a package."""
        self.hint_label.setVisible(False)
        self.scroll_area.setVisible(True)

        label = getattr(package, "label", "") or ""
        self.title_label.setText(label or package.package)
        if label and label != package.package:
            self.package_label.setText(package.package)
            self.package_label.setVisible(True)
        else:
            self.package_label.setVisible(False)
        self.path_label.setText(package.path or "—")

        enabled = package.status != STATUS_DISABLED
        self.status_badge.setText(
            strings["stat_en"] if enabled else strings["stat_dis"]
        )
        self.status_badge.setProperty("state", "enabled" if enabled else "disabled")
        self.status_badge.style().unpolish(self.status_badge)
        self.status_badge.style().polish(self.status_badge)

        is_system = package.app_type == TYPE_SYSTEM
        self.type_badge.setText(
            strings["type_sys"] if is_system else strings["type_user"]
        )

        if uad_info:
            uad_list = uad_info.get("list", "—")
            removal = uad_info.get("removal", "—")
            self.uad_meta_label.setText(
                f"<b>{strings.get('info_uad_list', 'List')}:</b> {uad_list}<br>"
                f"<b>{strings.get('info_uad_removal', 'Removal')}:</b> {removal}"
            )
            description = (uad_info.get("description") or "").strip()
            self.description_label.setText(description or strings.get("no_info", ""))
            self.description_label.setVisible(True)
            self.description_caption.setVisible(True)
        else:
            self.uad_meta_label.setText(strings.get("no_info", "No info"))
            self.description_label.setVisible(False)
            self.description_caption.setVisible(False)
