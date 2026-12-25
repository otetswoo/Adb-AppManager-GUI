"""Dialog for pasting a text list of package names to mark, disable or uninstall."""

import re
from typing import List, Sequence

from PyQt5.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from ..core.adb_controller import PackageInfo
from ..utils.validators import validate_package_name

_SPLIT_RE = re.compile(r"[\s,;]+")


def parse_package_list(text: str) -> List[str]:
    """Split pasted text into unique valid package names, preserving order."""
    result: List[str] = []
    seen = set()
    for token in _SPLIT_RE.split(text or ""):
        token = token.strip()
        if not token or not validate_package_name(token):
            continue
        if token not in seen:
            seen.add(token)
            result.append(token)
    return result


class BatchInputDialog(QDialog):
    """Paste package names; returns matched packages and the chosen action."""

    def __init__(
        self,
        packages: Sequence[PackageInfo],
        strings: dict,
        parent=None,
    ):
        super().__init__(parent)
        self.packages = list(packages)
        self.strings = strings
        self._known = {p.package for p in self.packages}
        self.matched: List[str] = []
        self.action = ""

        self.setWindowTitle(strings["batch_title"])
        self.resize(640, 470)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        hint = QLabel(strings["batch_hint"])
        hint.setObjectName("hintLabel")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText(strings["batch_placeholder"])
        self.editor.textChanged.connect(self._update_summary)
        layout.addWidget(self.editor, 1)

        self.summary_label = QLabel()
        self.summary_label.setObjectName("dimLabel")
        self.summary_label.setWordWrap(True)
        layout.addWidget(self.summary_label)

        self.unknown_label = QLabel()
        self.unknown_label.setObjectName("hintLabel")
        self.unknown_label.setWordWrap(True)
        layout.addWidget(self.unknown_label)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.mark_btn = QPushButton(strings["batch_mark"])
        self.mark_btn.setObjectName("primaryButton")
        self.mark_btn.clicked.connect(lambda: self._accept("mark"))
        buttons.addWidget(self.mark_btn)
        self.disable_btn = QPushButton(strings["batch_disable"])
        self.disable_btn.clicked.connect(lambda: self._accept("disable"))
        buttons.addWidget(self.disable_btn)
        self.uninstall_btn = QPushButton(strings["batch_uninstall"])
        self.uninstall_btn.setObjectName("dangerButton")
        self.uninstall_btn.clicked.connect(lambda: self._accept("uninstall"))
        buttons.addWidget(self.uninstall_btn)
        buttons.addStretch(1)
        self.cancel_btn = QPushButton(strings["btn_cancel"])
        self.cancel_btn.clicked.connect(self.reject)
        buttons.addWidget(self.cancel_btn)
        layout.addLayout(buttons)

        self._update_summary()

    def parsed_packages(self) -> List[str]:
        return parse_package_list(self.editor.toPlainText())

    def _update_summary(self) -> None:
        parsed = self.parsed_packages()
        matched = [name for name in parsed if name in self._known]
        missing = [name for name in parsed if name not in self._known]
        self.matched = matched
        self.summary_label.setText(
            self.strings["batch_summary"].format(len(matched), len(missing))
        )
        if missing:
            preview = ", ".join(missing[:8]) + ("…" if len(missing) > 8 else "")
            self.unknown_label.setText(self.strings["batch_unknown"].format(preview))
        else:
            self.unknown_label.setText("")
        enabled = bool(matched)
        self.mark_btn.setEnabled(enabled)
        self.disable_btn.setEnabled(enabled)
        self.uninstall_btn.setEnabled(enabled)

    def _accept(self, action: str) -> None:
        self._update_summary()
        if not self.matched:
            self.summary_label.setText(self.strings["batch_none"])
            return
        self.action = action
        self.accept()
