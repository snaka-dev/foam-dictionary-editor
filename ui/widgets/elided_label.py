# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""A one-line label that shortens its text to the width it is given.

A plain ``QLabel`` asks for the full width of its text, and a layout passes
that on as the window's minimum: a long path in a label widens the whole
window (the comparison banner took the main window from 1200 px to 1497 px
for a reference case in a deep folder). This label asks for next to nothing,
takes what the layout has left, and puts the full text on its tooltip.
"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

from ui.plain_text import plain_tip

# Narrower than this and the text is only an ellipsis; the layout may still
# squeeze the label to it.
_MIN_WIDTH = 40


class ElidedLabel(QLabel):
    """Shows ``full_text`` shortened in the middle to fit; the tooltip holds it whole.

    In the middle, not at the end: the informative half of a path is its tail.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._full_text = ""
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    def full_text(self) -> str:
        return self._full_text

    def set_full_text(self, text: str) -> None:
        self._full_text = text
        self.setToolTip(plain_tip(text))
        self._refit()

    def minimumSizeHint(self) -> QSize:  # noqa: N802 -- Qt override
        return QSize(_MIN_WIDTH, super().minimumSizeHint().height())

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 -- Qt override
        super().resizeEvent(event)
        self._refit()

    def _refit(self) -> None:
        width = max(_MIN_WIDTH, self.width())
        self.setText(
            self.fontMetrics().elidedText(self._full_text, Qt.TextElideMode.ElideMiddle, width)
        )
