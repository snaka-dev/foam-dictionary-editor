# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Case > Lesson Recording > Start…: the name and folder the guide will call ``$VARIABLE``."""
from __future__ import annotations

import os
import re

from PySide6.QtWidgets import (
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from i18n import tr
from ui.plain_text import PlainDialog

VARIABLE_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


class LessonStartDialog(PlainDialog):
    """Asks for the path variable (name and folder) of a new recording."""

    def __init__(self, case_dir: str, variable: str, root: str, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Start Lesson Recording"))
        self._case_name = os.path.basename(os.path.abspath(case_dir))
        intro = QLabel(
            tr(
                "Your folder names never appear in the guide: the folder below is written "
                "as the variable instead, so students can use their own."
            )
        )
        intro.setWordWrap(True)
        self._name = QLineEdit(variable)
        self._root = QLineEdit(root)
        browse = QPushButton(tr("Browse…"))
        browse.clicked.connect(self._browse)
        root_row = QHBoxLayout()
        root_row.addWidget(self._root, 1)
        root_row.addWidget(browse)
        self._preview = QLabel()
        self._preview.setTextInteractionFlags(self._preview.textInteractionFlags().TextSelectableByMouse)
        form = QFormLayout()
        form.addRow(tr("Variable name:"), self._name)
        form.addRow(tr("Folder:"), root_row)
        form.addRow(tr("In the guide:"), self._preview)
        self._buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self._buttons.accepted.connect(self.accept)
        self._buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addLayout(form)
        layout.addWidget(self._buttons)
        self._name.textChanged.connect(self._refresh)
        self._root.textChanged.connect(self._refresh)
        self._refresh()
        self.setMinimumWidth(480)

    def _browse(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, tr("Folder"), self._root.text())
        if chosen:
            self._root.setText(chosen)

    def variable(self) -> str:
        return self._name.text().strip()

    def root(self) -> str:
        return self._root.text().strip()

    def is_valid(self) -> bool:
        return bool(VARIABLE_RE.fullmatch(self.variable())) and bool(self.root())

    def _refresh(self) -> None:
        if VARIABLE_RE.fullmatch(self.variable()):
            self._preview.setText(f"${self.variable()}/{self._case_name}")
        else:
            self._preview.setText(
                tr("The variable name must start with a letter or _ and use only letters, digits and _.")
            )
        ok = self._buttons.button(QDialogButtonBox.StandardButton.Ok)
        ok.setEnabled(self.is_valid())
