"""Adwaita-style theme definitions, Qt palette and stylesheet builder.

The palette follows GNOME Adwaita (fresh GNOME 47/48 look): window background
#fafafa / #242424, white cards, GNOME blue #3584e4 accent, soft 12 px corners
and a flat headerbar. A matching QPalette is applied to QApplication so native
Fusion primitives (combo arrows, menus) match the stylesheet.
"""

from pathlib import Path

from PyQt5.QtGui import QColor, QPalette

from .constants import THEME_DARK, THEME_LIGHT

_ICONS_DIR = Path(__file__).resolve().parent.parent / "ui" / "icons"
_CHECK_SVG = (_ICONS_DIR / "check.svg").as_posix()

THEMES = {
    THEME_DARK: {
        "bg": "#242424",
        "headerbar_bg": "#242424",
        "surface": "#2e2e2e",
        "surface2": "#363636",
        "surface3": "#454545",
        "border": "#4a4a4a",
        "text": "#ffffff",
        "text_dim": "#b0b0b0",
        "accent": "#3584e4",
        "accent_hover": "#62a0ea",
        "accent_text": "#ffffff",
        "green": "#8ff0a4",
        "red": "#ff7b63",
        "yellow": "#f8e45c",
        "row_disabled_bg": "#292929",
        "row_disabled_text": "#7a7a7a",
        "selection_bg": "#2b4a73",
        "input_bg": "#1e1e1e",
        "button_bg": "#363636",
        "button_hover": "#404040",
        "button_active": "#4a4a4a",
    },
    THEME_LIGHT: {
        "bg": "#fafafa",
        "headerbar_bg": "#fafafa",
        "surface": "#ffffff",
        "surface2": "#f2f2f2",
        "surface3": "#e8e8e8",
        "border": "#d4d4d4",
        "text": "#2e3436",
        "text_dim": "#77767b",
        "accent": "#3584e4",
        "accent_hover": "#1b6fd1",
        "accent_text": "#ffffff",
        "green": "#26a269",
        "red": "#e01b24",
        "yellow": "#e5a50a",
        "row_disabled_bg": "#f6f6f6",
        "row_disabled_text": "#9a9996",
        "selection_bg": "#d7e8fb",
        "input_bg": "#ffffff",
        "button_bg": "#ffffff",
        "button_hover": "#f2f2f2",
        "button_active": "#e6e6e6",
    },
}


_ACTIVE_THEME = THEMES[THEME_DARK]


def set_active_theme(theme: dict) -> None:
    """Remember the active palette for custom-painted widgets."""
    global _ACTIVE_THEME
    _ACTIVE_THEME = theme


def get_active_theme() -> dict:
    """Return the active palette used by custom-painted widgets."""
    return _ACTIVE_THEME


def build_palette(theme: dict) -> QPalette:
    """Build a QPalette matching an Adwaita theme palette."""
    palette = QPalette()
    roles = {
        QPalette.Window: theme["bg"],
        QPalette.WindowText: theme["text"],
        QPalette.Base: theme["input_bg"],
        QPalette.AlternateBase: theme["surface2"],
        QPalette.ToolTipBase: theme["surface"],
        QPalette.ToolTipText: theme["text"],
        QPalette.Text: theme["text"],
        QPalette.Button: theme["button_bg"],
        QPalette.ButtonText: theme["text"],
        QPalette.BrightText: theme["red"],
        QPalette.Highlight: theme["accent"],
        QPalette.HighlightedText: theme["accent_text"],
        QPalette.Link: theme["accent"],
        QPalette.PlaceholderText: theme["text_dim"],
    }
    for role, color in roles.items():
        palette.setColor(role, QColor(color))
    for role in (QPalette.Text, QPalette.ButtonText, QPalette.WindowText):
        palette.setColor(QPalette.Disabled, role, QColor(theme["text_dim"]))
    palette.setColor(QPalette.Disabled, QPalette.Base, QColor(theme["surface"]))
    palette.setColor(QPalette.Disabled, QPalette.Button, QColor(theme["surface"]))
    return palette


def build_stylesheet(theme: dict) -> str:
    """Build the application-wide Adwaita-style Qt stylesheet."""
    return f"""
    * {{
        font-family: "Adwaita Sans", "Cantarell", "Inter", "Noto Sans", "DejaVu Sans", sans-serif;
        font-size: 10pt;
    }}

    QMainWindow, QDialog {{
        background-color: {theme['bg']};
        color: {theme['text']};
    }}
    QMainWindow#mainWindow, QWidget#windowRoot {{
        background-color: transparent;
        border: none;
    }}
    QFrame#windowFrame {{
        background-color: {theme['bg']};
        border: 1px solid {theme['border']};
        border-radius: 12px;
    }}
    QFrame#statusBar {{
        background-color: transparent;
        border: none;
        border-top: 1px solid {theme['border']};
        border-bottom-left-radius: 12px;
        border-bottom-right-radius: 12px;
    }}
    QPushButton#windowButton, QPushButton#windowCloseButton {{
        background-color: transparent;
        border: none;
        border-radius: 14px;
        padding: 0;
        min-height: 0;
        min-width: 0;
        font-size: 13pt;
        font-weight: 600;
        color: {theme['text_dim']};
    }}
    QPushButton#windowButton:hover {{
        background-color: {theme['surface2']};
        color: {theme['text']};
    }}
    QPushButton#windowCloseButton:hover {{
        background-color: {theme['red']};
        color: {theme['accent_text']};
    }}

    QWidget {{
        color: {theme['text']};
    }}

    QFrame#headerBar {{
        background-color: {theme['headerbar_bg']};
        border: none;
        border-bottom: 1px solid {theme['border']};
        border-top-left-radius: 12px;
        border-top-right-radius: 12px;
    }}

    QFrame#infoPanel, QFrame#pathBar {{
        background-color: {theme['surface']};
        border: 1px solid {theme['border']};
        border-radius: 12px;
    }}
    QFrame#pageHeader {{
        background-color: transparent;
        border: none;
        border-bottom: 1px solid {theme['border']};
        border-radius: 0;
    }}
    QFrame#filterBar {{
        background-color: transparent;
        border: none;
        border-radius: 0;
    }}
    QFrame#actionBar {{
        background-color: transparent;
        border: none;
        border-top: 1px solid {theme['border']};
        border-radius: 0;
    }}

    QFrame#deviceCard, QFrame#modeCard {{
        background-color: {theme['surface']};
        border: 1px solid {theme['border']};
        border-radius: 12px;
    }}
    QFrame#deviceCard:hover, QFrame#modeCard:hover {{
        background-color: {theme['surface2']};
        border-color: {theme['border']};
    }}
    QFrame#emptyState {{
        background-color: transparent;
        border: 1px dashed {theme['border']};
        border-radius: 12px;
    }}
    QFrame#mirrorPanel {{
        background-color: {theme['surface']};
        border: 1px solid {theme['border']};
        border-radius: 12px;
    }}
    QFrame#badge {{
        background-color: {theme['surface3']};
        border: none;
        border-radius: 10px;
    }}

    QLabel#appTitle {{
        font-size: 12.5pt;
        font-weight: 700;
    }}
    QLabel#pageTitle {{
        font-size: 15pt;
        font-weight: 700;
    }}
    QLabel#cardTitle {{
        font-size: 12pt;
        font-weight: 700;
    }}
    QLabel#cardDesc, QLabel#appSubtitle, QLabel#hintLabel, QLabel#dimLabel {{
        color: {theme['text_dim']};
    }}
    QLabel#cardDesc {{
        font-size: 9.5pt;
    }}
    QLabel#mono {{
        font-family: "DejaVu Sans Mono", "Noto Sans Mono", monospace;
        font-size: 9.5pt;
    }}
    QLabel#sectionTitle {{
        font-weight: 700;
        color: {theme['text_dim']};
        font-size: 9pt;
        letter-spacing: 0.5px;
        text-transform: uppercase;
    }}
    QLabel#infoTitle {{
        font-size: 12pt;
        font-weight: 700;
    }}
    QLabel#statusBadge {{
        border-radius: 10px;
        padding: 2px 10px;
        font-weight: 600;
    }}
    QLabel#statusBadge[state="enabled"] {{
        color: {theme['green']};
        background-color: {theme['surface3']};
    }}
    QLabel#statusBadge[state="disabled"] {{
        color: {theme['red']};
        background-color: {theme['surface3']};
    }}
    QLabel#typeBadge {{
        border-radius: 10px;
        padding: 2px 10px;
        color: {theme['accent']};
        background-color: {theme['surface3']};
    }}
    QLabel#badgeText {{
        color: {theme['accent']};
        font-weight: 700;
    }}

    QPushButton {{
        background-color: {theme['button_bg']};
        color: {theme['text']};
        border: 1px solid {theme['border']};
        border-radius: 8px;
        padding: 7px 16px;
        min-height: 20px;
    }}
    QPushButton:hover {{
        background-color: {theme['button_hover']};
    }}
    QPushButton:focus {{
        border-color: {theme['accent']};
        outline: none;
    }}
    QPushButton:pressed {{
        background-color: {theme['button_active']};
    }}
    QPushButton:disabled {{
        color: {theme['text_dim']};
        border-color: {theme['border']};
        background-color: {theme['surface']};
    }}
    QPushButton#primaryButton {{
        background-color: {theme['accent']};
        color: {theme['accent_text']};
        border: 1px solid {theme['accent']};
        font-weight: 700;
    }}
    QPushButton#primaryButton:hover {{
        background-color: {theme['accent_hover']};
        border-color: {theme['accent_hover']};
    }}
    QPushButton#primaryButton:disabled {{
        background-color: {theme['surface2']};
        color: {theme['text_dim']};
        border-color: {theme['border']};
    }}
    QPushButton#dangerButton {{
        color: {theme['red']};
        border-color: {theme['red']};
        background-color: transparent;
    }}
    QPushButton#dangerButton:hover {{
        background-color: {theme['red']};
        color: {theme['accent_text']};
    }}
    QPushButton#dangerButton:disabled {{
        color: {theme['text_dim']};
        border-color: {theme['border']};
    }}
    QPushButton#ghostButton {{
        background-color: transparent;
        border-color: transparent;
        color: {theme['accent']};
    }}
    QPushButton#ghostButton:hover {{
        background-color: {theme['surface2']};
        border-color: {theme['border']};
    }}
    QPushButton#optionsToggle {{
        background-color: transparent;
        border-color: transparent;
        color: {theme['accent']};
        padding: 4px 8px;
        font-weight: 600;
    }}
    QPushButton#optionsToggle:hover {{
        background-color: {theme['surface2']};
    }}
    QPushButton#gearButton {{
        background-color: transparent;
        border-color: transparent;
        color: {theme['text']};
        padding: 2px;
        font-size: 15pt;
    }}
    QPushButton#gearButton:hover {{
        background-color: {theme['surface2']};
        border-color: {theme['border']};
    }}
    QPushButton#gearButton:checked {{
        background-color: {theme['surface3']};
        border-color: {theme['border']};
    }}
    QPushButton#segmentButton {{
        background-color: transparent;
        color: {theme['text_dim']};
        border: 1px solid {theme['border']};
        border-radius: 8px;
        padding: 6px 14px;
    }}
    QPushButton#segmentButton:hover {{
        background-color: {theme['surface2']};
    }}
    QPushButton#segmentButton:checked {{
        background-color: {theme['accent']};
        color: {theme['accent_text']};
        border-color: {theme['accent']};
        font-weight: 700;
    }}
    QPushButton#recommendedAppButton {{
        background-color: {theme['surface']};
        color: {theme['text']};
        border: 1px solid {theme['border']};
        border-radius: 12px;
        padding: 12px 16px;
        text-align: left;
        font-weight: 600;
    }}
    QPushButton#recommendedAppButton:hover {{
        background-color: {theme['surface2']};
        border-color: {theme['accent']};
    }}
    QPushButton#recommendedAppButton:disabled {{
        color: {theme['text_dim']};
        background-color: {theme['surface']};
    }}

    QLineEdit {{
        background-color: {theme['input_bg']};
        color: {theme['text']};
        border: 1px solid {theme['border']};
        border-radius: 8px;
        padding: 7px 12px;
        selection-background-color: {theme['selection_bg']};
    }}
    QLineEdit:focus {{
        border-color: {theme['accent']};
        outline: none;
    }}
    QComboBox {{
        background: transparent;
        border: none;
        padding: 0;
    }}
    QComboBox::drop-down {{
        border: none;
        width: 0px;
    }}
    QComboBox::down-arrow {{
        image: none;
    }}
    QComboBox QAbstractItemView {{
        background-color: {theme['surface']};
        color: {theme['text']};
        border: 1px solid {theme['border']};
        border-radius: 10px;
        padding: 4px;
        outline: none;
        selection-background-color: {theme['selection_bg']};
        selection-color: {theme['text']};
    }}
    QComboBox QAbstractItemView::item {{
        padding: 7px 12px;
        min-height: 24px;
        border-radius: 6px;
    }}

    QTableWidget {{
        background-color: {theme['surface']};
        alternate-background-color: {theme['surface']};
        border: 1px solid {theme['border']};
        border-radius: 12px;
        gridline-color: transparent;
        selection-background-color: {theme['selection_bg']};
        selection-color: {theme['text']};
        outline: 0;
    }}
    QTableWidget::item {{
        padding: 6px 8px;
        border: none;
    }}
    QHeaderView::section {{
        background-color: {theme['surface']};
        color: {theme['text_dim']};
        border: none;
        border-bottom: 1px solid {theme['border']};
        padding: 8px;
        font-weight: 700;
        font-size: 9pt;
    }}
    QTableCornerButton::section {{
        background-color: {theme['surface']};
        border: none;
    }}

    QProgressBar {{
        background-color: {theme['surface3']};
        border: none;
        border-radius: 4px;
        text-align: center;
        color: {theme['text']};
        max-height: 6px;
    }}
    QProgressBar::chunk {{
        background-color: {theme['accent']};
        border-radius: 4px;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 10px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: {theme['surface3']};
        border-radius: 5px;
        min-height: 30px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {theme['text_dim']};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 10px;
        margin: 2px;
    }}
    QScrollBar::handle:horizontal {{
        background: {theme['surface3']};
        border-radius: 5px;
        min-width: 30px;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0;
    }}

    QMenu {{
        background-color: {theme['surface']};
        border: 1px solid {theme['border']};
        border-radius: 10px;
        padding: 4px;
    }}
    QMenu::item {{
        padding: 6px 22px 6px 10px;
        border-radius: 6px;
    }}
    QMenu::item:selected {{
        background-color: {theme['selection_bg']};
    }}

    QStatusBar {{
        background-color: {theme['bg']};
        color: {theme['text_dim']};
    }}
    QStatusBar::item {{
        border: none;
    }}

    QTextEdit, QTextBrowser, QPlainTextEdit {{
        background-color: {theme['input_bg']};
        color: {theme['text']};
        border: 1px solid {theme['border']};
        border-radius: 10px;
        padding: 8px;
        selection-background-color: {theme['selection_bg']};
    }}
    QTextEdit:focus, QPlainTextEdit:focus {{
        border-color: {theme['accent']};
    }}
    QCheckBox {{
        spacing: 8px;
    }}
    QCheckBox::indicator {{
        width: 18px;
        height: 18px;
        border-radius: 5px;
        border: 2px solid {theme['text_dim']};
        background-color: transparent;
    }}
    QCheckBox::indicator:hover {{
        border-color: {theme['accent']};
    }}
    QCheckBox::indicator:checked {{
        background-color: {theme['accent']};
        border-color: {theme['accent']};
        image: url("{_CHECK_SVG}");
    }}
    QCheckBox::indicator:checked:disabled {{
        background-color: {theme['surface3']};
        border-color: {theme['surface3']};
    }}
    QCheckBox::indicator:disabled {{
        border-color: {theme['border']};
    }}
    QToolTip {{
        background-color: {theme['surface']};
        color: {theme['text']};
        border: 1px solid {theme['border']};
        padding: 4px 8px;
    }}
    QSlider::groove:horizontal {{
        height: 4px;
        background: {theme['surface3']};
        border-radius: 2px;
    }}
    QSlider::sub-page:horizontal {{
        background: {theme['accent']};
        border-radius: 2px;
    }}
    QSlider::handle:horizontal {{
        background: {theme['surface']};
        border: 1px solid {theme['border']};
        width: 14px;
        height: 14px;
        margin: -6px 0;
        border-radius: 8px;
    }}

    QSplitter::handle {{
        background-color: transparent;
    }}

    QScrollArea {{
        background: transparent;
        border: none;
    }}
    """
