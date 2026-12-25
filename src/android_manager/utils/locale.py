"""System locale detection for Russian and English."""

import locale
import os
from typing import Optional

from .constants import LANG_EN, LANG_RU, SUPPORTED_LANGUAGES


def resolve_language(setting: Optional[str]) -> str:
    """Return effective language code for a stored preference.

    ``auto`` (or an empty value) means "detect from the system environment".
    Unknown values also fall back to detection.
    """
    if setting in SUPPORTED_LANGUAGES:
        return setting
    return detect_system_language()


def detect_system_language() -> str:
    """Detect whether the user's environment prefers Russian or English.

    Order of checks:
    1. POSIX locale environment variables (LC_ALL, LC_MESSAGES, LANG) — the
       most reliable source inside a terminal and desktop session.
    2. Qt's system locale (when PyQt5 is available).
    3. Python's ``locale`` module.

    Any Russian locale (``ru_RU.UTF-8``, ``ru_RU``, ``ru``) selects Russian;
    everything else falls back to English.
    """
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var, "").strip()
        if value:
            return _match_language(value)

    qt_language = _qt_system_language()
    if qt_language:
        return _match_language(qt_language)

    try:
        code = locale.getdefaultlocale()[0] or ""
    except Exception:
        code = ""
    return _match_language(code)


def _match_language(value: str) -> str:
    """Map a locale-like string to a supported language code."""
    normalized = value.lower().replace("-", "_")
    if normalized.startswith("ru"):
        return LANG_RU
    return LANG_EN


def _qt_system_language() -> str:
    """Return Qt's system locale name or an empty string if unavailable."""
    try:
        from PyQt5.QtCore import QLocale

        return QLocale.system().name()
    except Exception:
        return ""
