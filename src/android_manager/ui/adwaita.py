"""Adwaita-styled controls used across the application."""

from PyQt5.QtCore import QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QComboBox

from ..utils.themes import get_active_theme


class AdwaitaComboBox(QComboBox):
    """Flat Adwaita dropdown button with a painted chevron.

    Replaces the default Fusion QComboBox frame and arrow, which look dated
    next to GNOME Adwaita widgets. The popup itself is styled via QSS.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hover = False
        self.setAttribute(Qt.WA_Hover, True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(36)
        self.setMaxVisibleItems(14)
        self.setFocusPolicy(Qt.StrongFocus)

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def sizeHint(self) -> QSize:
        metrics = QFontMetrics(self.font())
        text_width = 0
        for index in range(self.count()):
            text_width = max(
                text_width, metrics.horizontalAdvance(self.itemText(index))
            )
        return QSize(max(110, text_width + 56), 36)

    def paintEvent(self, event) -> None:
        theme = get_active_theme()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        enabled = self.isEnabled()
        if not enabled:
            background = theme["surface"]
            foreground = theme["text_dim"]
            border = theme["border"]
        else:
            try:
                popup_open = self.view().isVisible()
            except Exception:
                popup_open = False
            active = self._hover or popup_open
            background = theme["button_hover"] if active else theme["button_bg"]
            foreground = theme["text"]
            border = theme["accent"] if self.hasFocus() else theme["border"]

        painter.setPen(QPen(QColor(border), 1.2))
        painter.setBrush(QColor(background))
        painter.drawRoundedRect(rect, 9.0, 9.0)

        text_rect = rect.adjusted(12, 0, -36, 0)
        metrics = QFontMetrics(self.font())
        text = metrics.elidedText(
            self.currentText(), Qt.ElideRight, int(max(0, text_rect.width()))
        )
        painter.setPen(QColor(foreground))
        painter.setFont(self.font())
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, text)

        chevron_x = rect.right() - 16.0
        chevron_y = rect.center().y()
        pen = QPen(QColor(foreground if enabled else theme["text_dim"]), 1.9)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        path = QPainterPath()
        path.moveTo(chevron_x - 4.5, chevron_y - 2.2)
        path.lineTo(chevron_x, chevron_y + 2.6)
        path.lineTo(chevron_x + 4.5, chevron_y - 2.2)
        painter.drawPath(path)
        painter.end()
