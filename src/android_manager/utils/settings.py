"""Persistent application preferences backed by QSettings."""

from PyQt5.QtCore import QSettings

from .constants import (
    ORG_NAME,
    APP_ID,
    SETTINGS_LANGUAGE,
    SETTINGS_THEME,
    THEME_DARK,
    LANG_AUTO,
)


class AppSettings:
    """Thin wrapper around QSettings with safe defaults."""

    def __init__(self):
        self._settings = QSettings(ORG_NAME, APP_ID)

    @property
    def language(self) -> str:
        """Stored language preference: auto, ru or en."""
        value = self._settings.value(SETTINGS_LANGUAGE, LANG_AUTO)
        return str(value) if value else LANG_AUTO

    @language.setter
    def language(self, value: str) -> None:
        self._settings.setValue(SETTINGS_LANGUAGE, value)
        self._settings.sync()

    @property
    def theme(self) -> str:
        """Stored theme name (dark or light)."""
        value = self._settings.value(SETTINGS_THEME, THEME_DARK)
        return str(value) if value else THEME_DARK

    @theme.setter
    def theme(self, value: str) -> None:
        self._settings.setValue(SETTINGS_THEME, value)
        self._settings.sync()
