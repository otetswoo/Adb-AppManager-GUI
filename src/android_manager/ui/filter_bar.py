"""Filter bar widget for searching and filtering packages."""

from PyQt5.QtCore import pyqtSignal, QTimer
from PyQt5.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QWidget,
)

from ..utils.constants import STATUS_DISABLED, STATUS_ENABLED
from .adwaita import AdwaitaComboBox


class FilterBar(QWidget):
    """Search, type/status filters and bulk-selection buttons."""

    filter_changed = pyqtSignal()
    select_all_requested = pyqtSignal()
    clear_selection_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("filterBar")
        self._setup_ui()
        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.timeout.connect(self.filter_changed.emit)

    def _setup_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(lambda: self.search_timer.start(200))
        layout.addWidget(self.search_input, 1)

        self.type_filter = AdwaitaComboBox()
        self.type_filter.currentIndexChanged.connect(self.filter_changed.emit)
        layout.addWidget(self.type_filter)

        self.status_filter = AdwaitaComboBox()
        self.status_filter.currentIndexChanged.connect(self.filter_changed.emit)
        layout.addWidget(self.status_filter)

        self.select_all_btn = QPushButton()
        self.select_all_btn.setObjectName("ghostButton")
        self.select_all_btn.clicked.connect(self.select_all_requested.emit)
        layout.addWidget(self.select_all_btn)

        self.clear_btn = QPushButton()
        self.clear_btn.setObjectName("ghostButton")
        self.clear_btn.clicked.connect(self.clear_selection_requested.emit)
        layout.addWidget(self.clear_btn)

    def update_language(self, strings: dict) -> None:
        self.search_input.setPlaceholderText(
            strings.get("search_ph", "Search package…")
        )
        self.select_all_btn.setText(strings.get("select_all_visible", "Select all"))
        self.clear_btn.setText(strings.get("clear_selection", "Clear"))

        type_data = self.type_filter.currentData()
        self.type_filter.blockSignals(True)
        self.type_filter.clear()
        self.type_filter.addItem(strings.get("type_all", "All types"), "all")
        self.type_filter.addItem(strings.get("type_user", "User"), "User")
        self.type_filter.addItem(strings.get("type_sys", "System"), "System")
        self._restore_combo(self.type_filter, type_data)
        self.type_filter.blockSignals(False)

        status_data = self.status_filter.currentData()
        self.status_filter.blockSignals(True)
        self.status_filter.clear()
        self.status_filter.addItem(strings.get("status_all", "All statuses"), "all")
        self.status_filter.addItem(
            strings.get("stat_en", STATUS_ENABLED), STATUS_ENABLED
        )
        self.status_filter.addItem(
            strings.get("stat_dis", STATUS_DISABLED), STATUS_DISABLED
        )
        self._restore_combo(self.status_filter, status_data)
        self.status_filter.blockSignals(False)

    @staticmethod
    def _restore_combo(combo: QComboBox, value) -> None:
        index = combo.findData(value)
        combo.setCurrentIndex(index if index >= 0 else 0)

    def get_search_text(self) -> str:
        return self.search_input.text().strip().lower()

    def get_type_filter(self) -> str:
        return self.type_filter.currentData() or "all"

    def get_status_filter(self) -> str:
        return self.status_filter.currentData() or "all"
