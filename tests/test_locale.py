"""Tests for automatic locale detection."""

import os
import sys

from src.android_manager.utils import locale as locale_mod
from src.android_manager.utils.locale import detect_system_language, resolve_language


def _clear_locale_env(monkeypatch):
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(locale_mod, "_qt_system_language", lambda: "")


def test_russian_locale_from_env(monkeypatch):
    _clear_locale_env(monkeypatch)
    monkeypatch.setenv("LANG", "ru_RU.UTF-8")
    assert detect_system_language() == "ru"


def test_english_locale_from_env(monkeypatch):
    _clear_locale_env(monkeypatch)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    assert detect_system_language() == "en"


def test_lc_all_has_priority(monkeypatch):
    _clear_locale_env(monkeypatch)
    monkeypatch.setenv("LC_ALL", "ru_RU.UTF-8")
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    assert detect_system_language() == "ru"


def test_qt_locale_used_when_env_is_empty(monkeypatch):
    _clear_locale_env(monkeypatch)
    monkeypatch.setattr(locale_mod, "_qt_system_language", lambda: "ru_RU")
    assert detect_system_language() == "ru"


def test_unknown_locale_falls_back_to_english(monkeypatch):
    _clear_locale_env(monkeypatch)
    monkeypatch.setattr(locale_mod, "_qt_system_language", lambda: "de_DE")
    assert detect_system_language() == "en"


def test_resolve_language_prefers_explicit_setting(monkeypatch):
    _clear_locale_env(monkeypatch)
    monkeypatch.setenv("LANG", "ru_RU.UTF-8")
    assert resolve_language("en") == "en"
    assert resolve_language("ru") == "ru"
    assert resolve_language("auto") == "ru"
    assert resolve_language(None) == "ru"
