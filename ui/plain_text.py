# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Text from a case is shown as the characters it is, never as markup.

Qt decides per string whether a message box, a label or a tooltip is rich
text: anything that looks like a tag on its first line is rendered as HTML.
A folder or patch called ``<img src=…>`` or ``<a href=…>click</a>`` therefore
drew a picture or a link inside FoDE's own dialog, in FoDE's voice. Nothing
runs from it, but a case from someone else must not be able to write the
dialogs.

Three tools, one per place such a name reaches:

* :func:`escape` for the few messages that are rich text on purpose
  (``Delete <b>{name}</b>?``) -- the name goes in escaped;
* :func:`plain_tip` for a tooltip built from a path, a name or file content;
* :func:`install_plain_message_boxes` for the static ``QMessageBox.warning``
  family, which is every message box but those few;
* :class:`PlainDialog` and :func:`make_labels_plain` for labels: every
  ``QLabel`` of the main window and of a dialog is plain text unless it set
  RichText itself. The toolbar's "File:" label drew a file named
  ``<img src=x><b>bold<`` as a broken picture and bold text.
"""
from __future__ import annotations

import html

from PySide6.QtCore import Qt
from PySide6.QtGui import QShowEvent
from PySide6.QtGui import Qt as _GuiQt  # where the binding puts mightBeRichText
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QMessageBox, QWidget

_INSTALLED_PROPERTY = "_fode_plain_message_boxes"


def escape(text: str) -> str:
    """*text* for use inside a rich-text message: shown literally."""
    return html.escape(str(text), quote=False)


def rich_lines(text: str) -> str:
    """Plain *text* as rich text that reads the same, line breaks included."""
    return escape(text).replace("\n", "<br>")


def plain_tip(text: str) -> str:
    """*text* as a tooltip that shows exactly those characters.

    A tooltip has no format switch, so text Qt would take for markup is
    wrapped as markup that renders it literally, white space kept (a patch's
    indented entries are shown in one). Anything else is returned unchanged
    and stays an ordinary plain tooltip.
    """
    if not text:
        return text
    text = str(text)
    if not _GuiQt.mightBeRichText(text):
        return text
    return f'<div style="white-space: pre-wrap">{escape(text)}</div>'


def make_labels_plain(root: QWidget | None) -> None:
    """Set every label under *root* that left its format to Qt's guess to plain text.

    A label that means its markup says so (``setTextFormat(RichText)``) and is
    left alone; the format then holds for whatever text the label is given later.
    """
    if root is None:
        return
    for label in root.findChildren(QLabel):
        if label.textFormat() == Qt.TextFormat.AutoText:
            label.setTextFormat(Qt.TextFormat.PlainText)


class PlainDialog(QDialog):
    """A dialog whose labels show their text as plain text.

    Every FoDE dialog derives from this instead of ``QDialog``: labels are
    built in forty constructors, and the moment a dialog is shown is the one
    place all of them pass. (A hook on the application's focus signal did
    the same without touching the dialogs, and crashed when a window was
    destroyed under it.)
    """

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 (Qt name)
        make_labels_plain(self)
        super().showEvent(event)


def _plain_box(icon: QMessageBox.Icon, default_buttons: QMessageBox.StandardButton):
    """A stand-in for one of QMessageBox's static functions, showing plain text."""

    def show(
        parent,
        title: str,
        text: str,
        buttons: QMessageBox.StandardButton = default_buttons,
        defaultButton: QMessageBox.StandardButton = QMessageBox.StandardButton.NoButton,  # noqa: N803
    ) -> QMessageBox.StandardButton:
        box = QMessageBox(icon, title, text, buttons, parent)
        box.setTextFormat(Qt.TextFormat.PlainText)
        if defaultButton != QMessageBox.StandardButton.NoButton:
            box.setDefaultButton(defaultButton)
        try:
            result = box.exec()
            clicked = box.clickedButton()
            # As the static functions answer: always the enum, never a bare int.
            if clicked is not None:
                return QMessageBox.StandardButton(box.standardButton(clicked))
            return QMessageBox.StandardButton(result)
        finally:
            box.deleteLater()

    return staticmethod(show)


def install_plain_message_boxes(app: QApplication | None = None) -> None:
    """Make plain text the format of ``QMessageBox.warning(...)`` and its three
    siblings, once per application.

    Those static calls -- a hundred of them -- build their box inside Qt, so
    there is no line in FoDE where a format could be set. They are replaced
    by functions that build the same box and set it. (An application-wide
    event filter catching each box as it is shown did the same in fewer
    lines, and ran a Python call for every event of every widget.) A box
    built by hand keeps the format its code gives it: ``_choose`` sets one.
    """
    app = app or QApplication.instance()  # type: ignore[assignment]
    if app is None or app.property(_INSTALLED_PROPERTY):
        return
    ok = QMessageBox.StandardButton.Ok
    yes_no = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
    QMessageBox.information = _plain_box(QMessageBox.Icon.Information, ok)  # type: ignore[method-assign]
    QMessageBox.warning = _plain_box(QMessageBox.Icon.Warning, ok)  # type: ignore[method-assign]
    QMessageBox.critical = _plain_box(QMessageBox.Icon.Critical, ok)  # type: ignore[method-assign]
    QMessageBox.question = _plain_box(QMessageBox.Icon.Question, yes_no)  # type: ignore[method-assign]
    app.setProperty(_INSTALLED_PROPERTY, True)
