"""Pytest configuration for headless Qt tests."""

import os
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault(
    "XDG_CONFIG_HOME",
    tempfile.mkdtemp(prefix="adb-app-manager-test-config-"),
)

import pytest  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402


@pytest.fixture(scope="session")
def qapp():
    """Provide a single QApplication instance for UI tests."""
    app = QApplication.instance() or QApplication([])
    yield app
