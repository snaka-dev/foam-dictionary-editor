# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""The strip above the Files/Cases tabs naming the cases that belong with the open one.

One row per case, each a link that asks for that case to be opened. It is the
part of the related-cases feature meant to be *seen*: the toolbar button says
there are related cases, this says which, without a click. Holds no logic --
MainWindow hands it the rows (ui/mixins/_case_nav_ops.py) and connects
``case_requested``; hidden while it has none. See DEVELOPER.md's "Case groups".
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QSizePolicy, QVBoxLayout

from ui.fonts import small_font
from ui.plain_text import plain_tip
from ui.theme import colors


class RelatedCasesBar(QFrame):
    #: A row was clicked: the case directory to open.
    case_requested = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._buttons: list[QPushButton] = []
        self._header = QLabel()
        self._header.setFont(small_font())
        self._header.setStyleSheet(f"color: {colors().secondary_text};")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(4, 3, 4, 3)
        self._layout.setSpacing(0)
        self._layout.addWidget(self._header)
        self.setStyleSheet(
            f"RelatedCasesBar {{ border-bottom: 1px solid {colors().separator}; }}"
        )
        # The column is as wide as the user made it: a long case name is
        # clipped (the tooltip has the path), it does not widen the column.
        self.setMinimumWidth(0)
        self._header.setMinimumWidth(0)
        self._header.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setVisible(False)

    def set_cases(self, header: str, rows: list[tuple[str, str]]) -> None:
        """Show *rows* of ``(label, case directory)`` under *header*; none hides the bar."""
        for button in self._buttons:
            self._layout.removeWidget(button)
            button.deleteLater()
        self._buttons = []
        self._header.setText(header)
        for label, path in rows:
            button = QPushButton(label)
            button.setFlat(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip(plain_tip(path))
            button.setMinimumWidth(0)
            button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            button.setStyleSheet(
                f"QPushButton {{ text-align: left; padding: 2px 4px;"
                f" color: {colors().file_extra_fg}; border: none; }}"
                "QPushButton:hover { text-decoration: underline; }"
            )
            button.clicked.connect(lambda _checked=False, p=path: self.case_requested.emit(p))
            self._layout.addWidget(button)
            self._buttons.append(button)
        self.setVisible(bool(rows))

    def rows(self) -> list[tuple[str, str]]:
        """The rows shown, as ``(label, case directory)``."""
        return [(b.text(), b.toolTip()) for b in self._buttons]

    def click_row(self, index: int) -> None:
        self._buttons[index].click()
