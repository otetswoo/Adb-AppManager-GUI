"""Table widget for the package list: app name, package, status and type icons."""

from typing import Iterable, List, Optional, Set

from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import (
    QApplication,
    QHeaderView,
    QMenu,
    QStyle,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
)

from ..core.adb_controller import PackageInfo
from ..core.apk_labels import friendly_package_name
from ..utils.constants import (
    STATUS_DISABLED,
    STATUS_ENABLED,
    THEME_DARK,
    TYPE_SYSTEM,
)
from ..utils.themes import THEMES

STATE_ROLE = Qt.UserRole + 1


class _BaseDelegate(QStyledItemDelegate):
    """Shared background/selection painting for custom cell delegates."""

    def __init__(self, theme: dict, parent=None):
        super().__init__(parent)
        self._theme = theme

    def set_theme(self, theme: dict) -> None:
        self._theme = theme

    def _paint_background(self, painter: QPainter, option, index) -> None:
        background = index.data(Qt.BackgroundRole)
        if isinstance(background, QBrush):
            painter.fillRect(option.rect, background)
        if option.state & QStyle.State_Selected:
            painter.fillRect(option.rect, QColor(self._theme["selection_bg"]))


class CheckBoxDelegate(_BaseDelegate):
    """Paint a theme-aware checkbox in the check column."""

    def paint(self, painter: QPainter, option, index) -> None:
        theme = self._theme
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        self._paint_background(painter, option, index)

        checked = index.data(Qt.CheckStateRole) == Qt.Checked
        size = 18.0
        rect = option.rect
        x = rect.x() + (rect.width() - size) / 2.0
        y = rect.y() + (rect.height() - size) / 2.0
        box = QRectF(x, y, size, size)

        if checked:
            painter.setPen(QPen(QColor(theme["accent"]), 1.2))
            painter.setBrush(QColor(theme["accent"]))
            painter.drawRoundedRect(box, 5.0, 5.0)
            pen = QPen(QColor(theme["accent_text"]), 2.0)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(pen)
            path = QPainterPath()
            path.moveTo(x + 4.4, y + 9.0)
            path.lineTo(x + 7.4, y + 12.0)
            path.lineTo(x + 13.0, y + 5.6)
            painter.drawPath(path)
        else:
            painter.setPen(QPen(QColor(theme["text_dim"]), 1.8))
            painter.setBrush(QColor(theme["input_bg"]))
            painter.drawRoundedRect(box, 5.0, 5.0)

        painter.restore()


class StatusDelegate(_BaseDelegate):
    """Paint status as a compact icon: green check for enabled, red minus for disabled."""

    def paint(self, painter: QPainter, option, index) -> None:
        theme = self._theme
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        self._paint_background(painter, option, index)

        state = index.data(STATE_ROLE)
        rect = option.rect
        cx = rect.center().x() + 0.5
        cy = rect.center().y() + 0.5
        radius = 8.0
        if state == "enabled":
            painter.setPen(QPen(QColor(theme["green"]), 1.2))
            painter.setBrush(QColor(theme["green"]))
            painter.drawEllipse(
                QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
            )
            pen = QPen(QColor(theme["accent_text"]), 1.9)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(pen)
            path = QPainterPath()
            path.moveTo(cx - 3.6, cy + 0.2)
            path.lineTo(cx - 1.1, cy + 2.7)
            path.lineTo(cx + 3.8, cy - 2.6)
            painter.drawPath(path)
        else:
            painter.setPen(QPen(QColor(theme["red"]), 1.6))
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(
                QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
            )
            pen = QPen(QColor(theme["red"]), 1.9)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.drawLine(QPointF(cx - 3.6, cy), QPointF(cx + 3.6, cy))
        painter.restore()


class TypeDelegate(_BaseDelegate):
    """Paint app type as an icon: chip for system, person for user."""

    def paint(self, painter: QPainter, option, index) -> None:
        theme = self._theme
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        self._paint_background(painter, option, index)

        state = index.data(STATE_ROLE)
        rect = option.rect
        cx = rect.center().x() + 0.5
        cy = rect.center().y() + 0.5
        if state == "system":
            pen = QPen(QColor(theme["accent"]), 1.7)
            pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(QRectF(cx - 5.5, cy - 5.5, 11, 11), 2.5, 2.5)
            for offset in (-3.5, 0.0, 3.5):
                painter.drawLine(
                    QPointF(cx + offset, cy - 5.5), QPointF(cx + offset, cy - 8.5)
                )
                painter.drawLine(
                    QPointF(cx + offset, cy + 5.5), QPointF(cx + offset, cy + 8.5)
                )
                painter.drawLine(
                    QPointF(cx - 5.5, cy + offset), QPointF(cx - 8.5, cy + offset)
                )
                painter.drawLine(
                    QPointF(cx + 5.5, cy + offset), QPointF(cx + 8.5, cy + offset)
                )
        else:
            pen = QPen(QColor(theme["text_dim"]), 1.7)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(QRectF(cx - 2.8, cy - 6.2, 5.6, 5.6))
            path = QPainterPath()
            path.moveTo(cx - 5.5, cy + 6.0)
            path.quadTo(cx, cy - 0.6, cx + 5.5, cy + 6.0)
            painter.drawPath(path)
        painter.restore()


class PackageTable(QTableWidget):
    """Package list with checkboxes, app names, status/type icons."""

    selection_changed = pyqtSignal(list)  # checked package names
    package_selected = pyqtSignal(str)  # current row package name

    COL_CHECK = 0
    COL_NAME = 1
    COL_PACKAGE = 2
    COL_STATUS = 3
    COL_TYPE = 4

    def __init__(self, parent=None):
        super().__init__(parent)
        self._packages: List[PackageInfo] = []
        self._visible: List[PackageInfo] = []
        self._checked: Set[str] = set()
        self._known: Set[str] = set()
        self._theme = THEMES[THEME_DARK]
        self._strings: dict = {}
        self._populating = False
        self._setup_ui()

    def _setup_ui(self) -> None:
        self.setColumnCount(5)
        self.setSelectionBehavior(QTableWidget.SelectRows)
        self.setSelectionMode(QTableWidget.ExtendedSelection)
        self.setEditTriggers(QTableWidget.NoEditTriggers)
        self.setShowGrid(False)
        self.setAlternatingRowColors(False)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(38)
        self.horizontalHeader().setHighlightSections(False)
        self.horizontalHeader().setSectionResizeMode(
            self.COL_PACKAGE, QHeaderView.Stretch
        )
        self.horizontalHeader().setSectionResizeMode(self.COL_NAME, QHeaderView.Stretch)
        self.horizontalHeader().setSectionResizeMode(self.COL_CHECK, QHeaderView.Fixed)
        self.horizontalHeader().setSectionResizeMode(self.COL_STATUS, QHeaderView.Fixed)
        self.horizontalHeader().setSectionResizeMode(self.COL_TYPE, QHeaderView.Fixed)
        self.setColumnWidth(self.COL_CHECK, 44)
        self.setColumnWidth(self.COL_STATUS, 78)
        self.setColumnWidth(self.COL_TYPE, 68)
        self._check_delegate = CheckBoxDelegate(self._theme, self)
        self._status_delegate = StatusDelegate(self._theme, self)
        self._type_delegate = TypeDelegate(self._theme, self)
        self.setItemDelegateForColumn(self.COL_CHECK, self._check_delegate)
        self.setItemDelegateForColumn(self.COL_STATUS, self._status_delegate)
        self.setItemDelegateForColumn(self.COL_TYPE, self._type_delegate)

        self.horizontalHeader().sectionClicked.connect(self._on_header_clicked)
        self.itemChanged.connect(self._on_item_changed)
        self.currentCellChanged.connect(self._on_current_changed)
        self.itemSelectionChanged.connect(self._on_selection_rows_changed)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

    # -- data -------------------------------------------------------------
    def set_packages(self, packages: List[PackageInfo], known_packages=None) -> None:
        self._packages = list(packages)
        self._visible = list(packages)
        if known_packages is not None:
            self._known = {p.package for p in known_packages}
        else:
            self._known = {p.package for p in packages}
        self._checked &= self._known
        self._populate()

    def _populate(self) -> None:
        self._populating = True
        self.setRowCount(0)
        for package in self._visible:
            row = self.rowCount()
            self.insertRow(row)

            check_item = QTableWidgetItem()
            check_item.setFlags(
                Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable
            )
            check_item.setCheckState(
                Qt.Checked if package.package in self._checked else Qt.Unchecked
            )
            check_item.setData(Qt.UserRole, package.package)
            self.setItem(row, self.COL_CHECK, check_item)

            display_name = package.label or friendly_package_name(package.package)
            name_item = QTableWidgetItem(display_name)
            name_item.setToolTip(package.package)
            self.setItem(row, self.COL_NAME, name_item)

            package_item = QTableWidgetItem(package.package)
            package_item.setToolTip(package.package)
            self.setItem(row, self.COL_PACKAGE, package_item)

            status_item = QTableWidgetItem("")
            status_item.setData(
                STATE_ROLE,
                "enabled" if package.status == STATUS_ENABLED else "disabled",
            )
            status_item.setToolTip(self._status_text(package.status))
            self.setItem(row, self.COL_STATUS, status_item)

            type_item = QTableWidgetItem("")
            type_item.setData(
                STATE_ROLE, "system" if package.app_type == TYPE_SYSTEM else "user"
            )
            type_item.setToolTip(self._type_text(package.app_type))
            self.setItem(row, self.COL_TYPE, type_item)

            self._style_row(row, package)
        self._populating = False
        self.selection_changed.emit(self.checked_packages())

    def _style_row(self, row: int, package: PackageInfo) -> None:
        theme = self._theme
        disabled = package.status == STATUS_DISABLED
        foreground = QColor(theme["row_disabled_text"] if disabled else theme["text"])
        dim = QColor(theme["row_disabled_text"] if disabled else theme["text_dim"])
        background = QColor(theme["row_disabled_bg"] if disabled else theme["surface"])

        for col in range(self.columnCount()):
            item = self.item(row, col)
            if item is None:
                continue
            item.setBackground(background)
            if col == self.COL_PACKAGE:
                item.setForeground(dim)
            elif col in (self.COL_NAME, self.COL_CHECK, self.COL_STATUS, self.COL_TYPE):
                item.setForeground(foreground)

    # -- localization / theme ---------------------------------------------
    def update_language(self, strings: dict) -> None:
        self._strings = strings
        self.setHorizontalHeaderLabels(
            [
                "",
                strings.get("col_app", "Application"),
                strings.get("col_package", "Package"),
                strings.get("col_status", "Status"),
                strings.get("col_type", "Type"),
            ]
        )
        if self._visible:
            self._populate()

    def update_theme(self, theme_data: dict) -> None:
        self._theme = theme_data
        self._check_delegate.set_theme(theme_data)
        self._status_delegate.set_theme(theme_data)
        self._type_delegate.set_theme(theme_data)
        self._populate()

    def update_label(self, package: str, label: str) -> None:
        """Update the app name in place after a label was resolved."""
        display_name = label or friendly_package_name(package)
        for row in range(self.rowCount()):
            pkg_item = self.item(row, self.COL_PACKAGE)
            if pkg_item is not None and pkg_item.text() == package:
                name_item = self.item(row, self.COL_NAME)
                if name_item is not None:
                    name_item.setText(display_name)
                return

    def _status_text(self, status: str) -> str:
        if status == STATUS_ENABLED:
            return self._strings.get("stat_en", "Enabled")
        return self._strings.get("stat_dis", "Disabled")

    def _type_text(self, app_type: str) -> str:
        if app_type == TYPE_SYSTEM:
            return self._strings.get("type_sys", "System")
        return self._strings.get("type_user", "User")

    # -- selection --------------------------------------------------------
    def checked_packages(self) -> List[str]:
        """Return all checked package names known to the current device."""
        return sorted(pkg for pkg in self._checked if pkg in self._known)

    def checked_count(self) -> int:
        return len(self.checked_packages())

    def check_packages(self, names: Iterable[str]) -> List[str]:
        """Check the given packages (even if hidden by a filter)."""
        matched = [name for name in names if name in self._known]
        for name in matched:
            self._checked.add(name)
        self._refresh_check_states()
        return matched

    def select_all_visible(self) -> None:
        """Check every package currently visible after filtering."""
        for package in self._visible:
            self._checked.add(package.package)
        self._refresh_check_states()

    def clear_selection(self) -> None:
        """Uncheck every package."""
        self._checked.clear()
        self._refresh_check_states()

    def _refresh_check_states(self) -> None:
        self._populating = True
        for row in range(self.rowCount()):
            item = self.item(row, self.COL_CHECK)
            package = self.item(row, self.COL_PACKAGE)
            if item is None or package is None:
                continue
            checked = package.text() in self._checked
            item.setCheckState(Qt.Checked if checked else Qt.Unchecked)
        self._populating = False
        self.selection_changed.emit(self.checked_packages())

    def get_selected_package(self) -> Optional[str]:
        """Return the package name in the current row."""
        row = self.currentRow()
        if row >= 0:
            item = self.item(row, self.COL_PACKAGE)
            if item:
                return item.text()
        return None

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._populating or item.column() != self.COL_CHECK:
            return
        package = item.data(Qt.UserRole)
        if not package:
            return
        if item.checkState() == Qt.Checked:
            self._checked.add(package)
        else:
            self._checked.discard(package)
        self.selection_changed.emit(self.checked_packages())

    def _on_current_changed(
        self, row: int, _col: int, _prev_row: int, _prev_col: int
    ) -> None:
        if row < 0:
            return
        item = self.item(row, self.COL_PACKAGE)
        if item:
            self.package_selected.emit(item.text())

    def _on_selection_rows_changed(self) -> None:
        package = self.get_selected_package()
        if package:
            self.package_selected.emit(package)

    def _on_header_clicked(self, section: int) -> None:
        if section == self.COL_CHECK:
            if self._visible and all(p.package in self._checked for p in self._visible):
                for package in self._visible:
                    self._checked.discard(package.package)
            else:
                for package in self._visible:
                    self._checked.add(package.package)
            self._refresh_check_states()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Space:
            row = self.currentRow()
            if row >= 0:
                item = self.item(row, self.COL_CHECK)
                if item is not None:
                    item.setCheckState(
                        Qt.Unchecked if item.checkState() == Qt.Checked else Qt.Checked
                    )
                    return
        super().keyPressEvent(event)

    # -- context menu -----------------------------------------------------
    def _show_context_menu(self, pos) -> None:
        item = self.itemAt(pos)
        if not item:
            return
        row = item.row()
        package_item = self.item(row, self.COL_PACKAGE)
        if package_item is None:
            return
        package = package_item.text()

        menu = QMenu(self)
        copy_action = menu.addAction(self._strings.get("copy_pkg", "Copy package name"))
        toggle_action = menu.addAction(
            self._strings.get("toggle_check", "Toggle check")
        )
        chosen = menu.exec_(self.viewport().mapToGlobal(pos))

        if chosen == copy_action:
            QApplication.clipboard().setText(package)
        elif chosen == toggle_action:
            check_item = self.item(row, self.COL_CHECK)
            if check_item is not None:
                check_item.setCheckState(
                    Qt.Unchecked
                    if check_item.checkState() == Qt.Checked
                    else Qt.Checked
                )
