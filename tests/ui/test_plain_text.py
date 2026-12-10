# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""A name from a case is shown as its characters, never rendered as markup.

Qt guesses per string whether a message box or a tooltip is rich text, so a
folder called ``<img src=x>`` or ``<a href=…>`` used to draw inside FoDE's
own dialogs.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import Qt as GuiQt
from PySide6.QtWidgets import QApplication, QMessageBox

from ui.plain_text import escape, install_plain_message_boxes, plain_tip, rich_lines

_HOSTILE = '<a href="http://example.invalid">click</a><img src="x">'


def test_escape_and_rich_lines_show_markup_literally():
    assert escape("<b>x</b> & y") == "&lt;b&gt;x&lt;/b&gt; &amp; y"
    assert rich_lines("a<b\nc") == "a&lt;b<br>c"


def test_plain_tip_leaves_ordinary_text_alone_and_defuses_markup():
    assert plain_tip("/home/user/case") == "/home/user/case"
    assert plain_tip("") == ""
    tip = plain_tip(_HOSTILE + "\n    indented")
    assert "<a " not in tip and "<img" not in tip and "&lt;a href" in tip
    assert "pre-wrap" in tip and "\n    indented" in tip
    assert GuiQt.mightBeRichText(_HOSTILE)  # what Qt would have made of it


def test_the_static_message_boxes_show_plain_text(main_window, monkeypatch):
    """QMessageBox.warning(...) and its siblings, as a hundred call sites use them."""
    import ui.plain_text as plain_text

    shown: list[tuple] = []
    monkeypatch.setattr(
        QMessageBox, "exec",
        lambda self: shown.append((self.textFormat(), self.text(), self.icon())) or 0,
    )
    # The functions themselves: the suite replaces the class attributes with
    # ones that refuse to open a dialog, so they are taken from the module.
    yes_no = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
    warn = plain_text._plain_box(QMessageBox.Icon.Warning, QMessageBox.StandardButton.Ok)
    ask = plain_text._plain_box(QMessageBox.Icon.Question, yes_no)
    warn.__func__(main_window, "Title", f"Could not open {_HOSTILE}")
    ask.__func__(main_window, "Title", _HOSTILE, yes_no, QMessageBox.StandardButton.No)
    assert [entry[0] for entry in shown] == [Qt.TextFormat.PlainText] * 2
    assert shown[0][2] == QMessageBox.Icon.Warning and shown[1][2] == QMessageBox.Icon.Question
    assert shown[0][1].endswith(_HOSTILE)


def test_install_replaces_the_four_static_functions(main_window):
    app = QApplication.instance()
    assert app.property("_fode_plain_message_boxes")  # MainWindow installed it
    install_plain_message_boxes()  # a second call changes nothing


def test_choose_is_plain_unless_asked_and_rich_text_keeps_the_name_literal(
    main_window, monkeypatch
):
    shown: list[tuple] = []
    monkeypatch.setattr(
        QMessageBox, "exec",
        lambda self: shown.append((self.textFormat(), self.text(), self.informativeText())) or 0,
    )
    role = QMessageBox.ButtonRole.AcceptRole
    main_window._choose("Title", f"Delete {_HOSTILE}?", [("go", "Go", role)])
    assert shown[0][0] == Qt.TextFormat.PlainText

    main_window._choose(
        "Title", f"Delete <b>{escape(_HOSTILE)}</b>?", [("go", "Go", role)],
        informative="line one\nline <two>", rich=True,
    )
    text_format, text, informative = shown[1]
    assert text_format == Qt.TextFormat.RichText
    assert "<a " not in text and "<img" not in text and text.startswith("Delete <b>&lt;a")
    assert informative == "line one<br>line &lt;two&gt;"


def test_the_case_folder_delete_question_escapes_the_folder_name(main_window, tmp_path, monkeypatch):
    folder = tmp_path / "<img src=x>"
    folder.mkdir()
    asked: list[tuple] = []
    monkeypatch.setattr(
        type(main_window), "_choose",
        lambda self, title, text, choices, **kw: asked.append((text, kw)) or None,
    )
    main_window._on_case_nav_delete_requested(str(folder))
    assert asked, "the delete question was not reached"
    text, kw = asked[0]
    assert "<img" not in text and "&lt;img src=x&gt;" in text and kw.get("rich") is True
    assert folder.exists()


def test_labels_are_plain_unless_they_ask_for_rich_text(main_window):
    """The toolbar's "File:" label drew such a name as a picture and bold text."""
    from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout

    from ui.plain_text import make_labels_plain

    assert main_window.current_file_label.textFormat() == Qt.TextFormat.PlainText
    assert main_window.current_case_label.textFormat() == Qt.TextFormat.PlainText

    dialog = QDialog(main_window)
    layout = QVBoxLayout(dialog)
    guessed = QLabel(f'Rename "{_HOSTILE}" to:')
    meant = QLabel("<b>bold on purpose</b>")
    meant.setTextFormat(Qt.TextFormat.RichText)
    layout.addWidget(guessed)
    layout.addWidget(meant)
    make_labels_plain(dialog)
    assert guessed.textFormat() == Qt.TextFormat.PlainText
    assert meant.textFormat() == Qt.TextFormat.RichText
    make_labels_plain(None)  # no window: nothing to do


def test_the_labels_that_mean_their_markup_say_so():
    from ui.dialogs.openfoam_resources_dialog import _link_label

    assert _link_label("https://example.invalid", "docs").textFormat() == Qt.TextFormat.RichText
