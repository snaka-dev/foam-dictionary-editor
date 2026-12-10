# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Case > Lesson Recording > Add Note…: the note's text and which picture goes with it."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QRadioButton,
    QVBoxLayout,
)

from i18n import tr
from ui.plain_text import PlainDialog

PICTURE_NONE = "none"
PICTURE_VIEW = "view"
PICTURE_TREE = "tree"


class LessonNoteDialog(PlainDialog):
    """A multi-line note and a choice of picture: none (the default), the 3-D view or the tree.

    A choice that has nothing to show right now is disabled rather than hidden,
    so the teacher sees it exists.
    """

    def __init__(self, parent=None, *, view_enabled: bool, tree_enabled: bool) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Add Note"))
        self._text = QPlainTextEdit()
        self._none = QRadioButton(tr("None"))
        self._view = QRadioButton(tr("3-D view"))
        self._tree = QRadioButton(tr("Tree"))
        self._none.setChecked(True)
        self._view.setEnabled(view_enabled)
        self._tree.setEnabled(tree_enabled)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("Picture:")))
        for button in (self._none, self._view, self._tree):
            row.addWidget(button)
        row.addStretch()
        self._buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self._buttons.accepted.connect(self.accept)
        self._buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr("Note for the guide:")))
        layout.addWidget(self._text)
        layout.addLayout(row)
        layout.addWidget(self._buttons)

    def note_text(self) -> str:
        return self._text.toPlainText().strip()

    def picture(self) -> str:
        """``"none"``, ``"view"`` or ``"tree"``."""
        if self._view.isChecked() and self._view.isEnabled():
            return PICTURE_VIEW
        if self._tree.isChecked() and self._tree.isEnabled():
            return PICTURE_TREE
        return PICTURE_NONE
