# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Case > Lesson Recording > Review Steps…: tidy a recorded lesson before the guide.

The steps on the left, the selected one as the guide will show it on the
right. Hiding, moving, merging, headings, comments and added notes are all
held in a ``services.lesson.LessonEdits`` and written to
``.fode-lesson/edits.json`` on Save; the recording itself is never changed.
The dialog holds no lesson logic: ``review``/``render_markdown`` do the work.
"""
from __future__ import annotations

import copy
import os
from dataclasses import replace

from PySide6.QtCore import QPoint, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QImageReader, QKeySequence, QPalette, QShortcut, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from i18n import tr
from services.lesson import (
    AddedNote,
    LessonEdits,
    LessonWording,
    LessonWriteRefused,
    NoteStep,
    PathMasker,
    RenderedStep,
    ReviewedStep,
    Step,
    next_same_file,
    render_markdown,
    review,
    save_edits,
)
from ui.menu_builder import BuiltMenu, MenuBuilder, exec_menu
from ui.plain_text import PlainDialog
from ui.widgets.flow_layout import FlowLayout

_ID_ROLE = Qt.ItemDataRole.UserRole
_REFRESH_DELAY_MS = 250
_UNDO_DEPTH = 20


class LessonReviewDialog(PlainDialog):
    """Non-modal, like Plot Results: a working window kept open beside the guide.

    Save keeps it open; Close asks Save / Close without Saving / Cancel over
    unsaved edits. The main window closes it (through :meth:`close_asking`)
    before anything that would leave it holding another case's edits.
    """

    # Generate Guide… was pressed; the edits are saved by then.
    generate_requested = Signal()

    def __init__(
        self,
        case_dir: str,
        steps: list[Step],
        edits: LessonEdits,
        wording: LessonWording,
        masker: PathMasker,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Review Steps"))
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self._case_dir = case_dir
        self._steps = steps
        self._recorded = {s.event_id: s for s in steps}
        self._saved = copy.deepcopy(edits)
        self.edits = copy.deepcopy(edits)
        self._wording = wording
        self._masker = masker
        self._case_name = os.path.basename(os.path.abspath(case_dir))
        self._reviewed: list[ReviewedStep] = []
        self._sections: dict[str, RenderedStep] = {}
        self._numbers: dict[str, int] = {}     # the number each row shows
        self._loading = False
        self.saved_any = False             # Save succeeded at least once
        # Undo: copies of the edits before each change, newest last. Typing in
        # one field of one step is one change (_typing names that field).
        self._undo: list[LessonEdits] = []
        self._redo: list[LessonEdits] = []      # what Undo took back, newest last
        self._typing: tuple[str, str] | None = None
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.setInterval(_REFRESH_DELAY_MS)
        self._refresh_timer.timeout.connect(self.refresh)
        self._build_ui()
        self.resize(1000, 700)
        self.refresh()
        if self.list.count():
            self.list.setCurrentRow(0)

    # ── construction ────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        intro = QLabel(tr(
            "Tidy the recorded steps before writing the guide. The recording itself is "
            "not changed: Reset All Edits always brings it back as recorded."
        ))
        intro.setWordWrap(True)

        self.style_combo = QComboBox()
        self.style_combo.addItem(tr("FoDE guide (menus and dialogs)"), "fode")
        self.style_combo.addItem(tr("Plain OpenFOAM guide (files and commands)"), "openfoam")
        self.style_combo.currentIndexChanged.connect(self.refresh)
        style_row = QHBoxLayout()
        style_row.addWidget(QLabel(tr("Preview as:")))
        style_row.addWidget(self.style_combo)
        style_row.addStretch(1)

        self.list = QListWidget()
        self.list.currentRowChanged.connect(self._on_row_changed)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._on_step_context_menu)

        self.up_btn = QPushButton(tr("Move Up"))
        self.up_btn.clicked.connect(lambda: self.move_current(-1))
        self.down_btn = QPushButton(tr("Move Down"))
        self.down_btn.clicked.connect(lambda: self.move_current(1))
        self.hide_btn = QPushButton(tr("Hide"))
        self.hide_btn.setToolTip(tr("Leave this step out of the guide, or put it back"))
        self.hide_btn.clicked.connect(self.toggle_hidden)
        self.merge_btn = QPushButton(tr("Merge with Next Edit"))
        self.merge_btn.setToolTip(tr(
            "Show this edit and the next edit of the same file as one change, from the "
            "first one's before to the second one's after. Edits that undo each other "
            "leave the guide."
        ))
        self.merge_btn.clicked.connect(self.merge_current)
        self.split_btn = QPushButton(tr("Split"))
        self.split_btn.setToolTip(tr("Undo the merge: show each edit as recorded"))
        self.split_btn.clicked.connect(self.split_current)
        self.add_note_btn = QPushButton(tr("Add Note After…"))
        self.add_note_btn.clicked.connect(self._on_add_note)
        self.remove_note_btn = QPushButton(tr("Remove Note"))
        self.remove_note_btn.setToolTip(tr(
            "Remove a note added here with Add Note After. A recorded note cannot be "
            "removed: Hide leaves it out of the guide."
        ))
        self.remove_note_btn.clicked.connect(self.remove_current_note)
        buttons = QWidget()
        flow = FlowLayout(buttons)
        for b in (self.up_btn, self.down_btn, self.hide_btn, self.merge_btn, self.split_btn,
                  self.add_note_btn, self.remove_note_btn):
            flow.addWidget(b)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(self.list, 1)
        left_layout.addWidget(buttons)

        self.state_label = QLabel()
        self.state_label.setWordWrap(True)
        self.preview = QTextBrowser()
        self.preview.setOpenLinks(False)
        self.title_edit = QLineEdit()
        self.title_edit.setToolTip(tr("Your own heading for this step; empty keeps the usual one"))
        self.title_edit.textChanged.connect(self._on_title_changed)
        self.comment_edit = QPlainTextEdit()
        self.comment_edit.setToolTip(tr("A paragraph of yours, shown after the step"))
        self.comment_edit.setMaximumHeight(90)
        self.comment_edit.textChanged.connect(self._on_comment_changed)
        self.note_edit = QPlainTextEdit()
        self.note_edit.setMaximumHeight(90)
        self.note_edit.textChanged.connect(self._on_note_changed)
        self.note_label = QLabel(tr("Note:"))
        self.no_shots_check = QCheckBox(tr("Leave out the screenshots"))
        self.no_shots_check.toggled.connect(self._on_no_shots_toggled)
        form = QFormLayout()
        form.addRow(tr("Heading:"), self.title_edit)
        form.addRow(self.note_label, self.note_edit)
        form.addRow(tr("Comment:"), self.comment_edit)
        form.addRow("", self.no_shots_check)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.addWidget(self.state_label)
        right_layout.addWidget(self.preview, 1)
        right_layout.addLayout(form)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([360, 640])

        self.undo_btn = QPushButton(tr("Undo"))
        self.undo_btn.setToolTip(tr("Take back the last change (Ctrl+Z)"))
        self.undo_btn.clicked.connect(self.undo)
        QShortcut(QKeySequence(QKeySequence.StandardKey.Undo), self, self.undo)
        self.redo_btn = QPushButton(tr("Redo"))
        self.redo_btn.setToolTip(tr("Make again the change Undo took back (Ctrl+Shift+Z)"))
        self.redo_btn.clicked.connect(self.redo)
        # The platform's Redo (Ctrl+Shift+Z here, Ctrl+Y on Windows) and Ctrl+Y everywhere.
        QShortcut(QKeySequence(QKeySequence.StandardKey.Redo), self, self.redo)
        if QKeySequence(QKeySequence.StandardKey.Redo) != QKeySequence("Ctrl+Y"):
            QShortcut(QKeySequence("Ctrl+Y"), self, self.redo)
        self.reset_btn = QPushButton(tr("Reset All Edits"))
        self.reset_btn.clicked.connect(self._on_reset)
        self.saved_label = QLabel()
        self.generate_btn = QPushButton(tr("Generate Guide…"))
        self.generate_btn.setToolTip(tr("Save, then write the guide; this window stays open"))
        self.generate_btn.clicked.connect(self._on_generate)
        self.save_btn = QPushButton(tr("Save"))
        self.save_btn.setToolTip(tr("Keep the edits for Generate Guide…; this window stays open"))
        self.save_btn.clicked.connect(self.save)
        self.close_btn = QPushButton(tr("Close"))
        self.close_btn.clicked.connect(self.reject)
        box = QHBoxLayout()
        for b in (self.undo_btn, self.redo_btn, self.reset_btn):
            box.addWidget(b)
        box.addStretch(1)
        box.addWidget(self.saved_label)
        for b in (self.generate_btn, self.save_btn, self.close_btn):
            box.addWidget(b)
        # No button answers Enter: typing a heading must not press one.
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
            b.setDefault(False)

        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addLayout(style_row)
        layout.addWidget(splitter, 1)
        layout.addLayout(box)

    # ── state ───────────────────────────────────────────────────────────────

    def guide_style(self) -> str:
        return str(self.style_combo.currentData())

    def current_id(self) -> str | None:
        item = self.list.currentItem()
        return None if item is None else str(item.data(_ID_ROLE))

    def _current(self) -> tuple[int, ReviewedStep] | None:
        sid = self.current_id()
        for k, r in enumerate(self._reviewed):
            if r.step.event_id == sid:
                return k, r
        return None

    def refresh(self) -> None:
        """Apply the edits, render the guide, rebuild the list keeping the selection."""
        self._refresh_timer.stop()
        keep = self.current_id()
        self._reviewed = review(self._steps, self.edits, self._case_dir)
        shown = [r.step for r in self._reviewed if r.in_guide]
        result = render_markdown(
            shown, self._wording, self._masker, case_name=self._case_name, style=self.guide_style()
        )
        self._sections = {s.event_id: s for s in result.sections}
        self._loading = True
        try:
            self.list.clear()
            n_next = 1
            disabled = self.palette().color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text)
            self._numbers = {}
            for r in self._reviewed:
                section = self._sections.get(r.step.event_id)
                self._numbers[r.step.event_id] = section.n if section is not None else n_next
                if section is not None:
                    n_next = section.n + 1
                    text = section.heading
                else:
                    text = self._heading(r.step, n_next)
                    if r.hidden:
                        text = tr("Hidden: {heading}").format(heading=text)
                    elif r.empty:
                        text = tr("No change left: {heading}").format(heading=text)
                    else:
                        text = tr("Not in this guide: {heading}").format(heading=text)
                if r.merged:
                    text = tr("{heading} (+{k} merged)").format(heading=text, k=len(r.merged))
                item = QListWidgetItem(text)
                item.setData(_ID_ROLE, r.step.event_id)
                if section is None:
                    item.setForeground(disabled)
                self.list.addItem(item)
            rows = [self.list.item(k).data(_ID_ROLE) for k in range(self.list.count())]
            if keep in rows:
                self.list.setCurrentRow(rows.index(keep))
        finally:
            self._loading = False
        self._show_current(load_fields=False)

    def _heading(self, step: Step, n: int) -> str:
        if step.title:
            return self._masker.mask(self._wording.custom_heading(n, step.title))
        return self._masker.mask(self._wording.step_heading(n, step))

    def _usual_title(self, step: Step) -> str:
        """The step's worded heading without its "Step n: ", as the teacher would type it."""
        heading = self._heading(replace(step, title=""), 1)
        prefix = self._masker.mask(self._wording.custom_heading(1, ""))
        return heading[len(prefix):] if prefix and heading.startswith(prefix) else heading

    def _schedule_refresh(self) -> None:
        self._refresh_timer.start()

    # ── showing the selected step ───────────────────────────────────────────

    def _on_row_changed(self, _row: int) -> None:
        if not self._loading:
            self._typing = None
            self._show_current(load_fields=True)

    def _show_current(self, *, load_fields: bool) -> None:
        cur = self._current()
        k, r = cur if cur is not None else (-1, None)
        self._update_buttons(k, r)
        if r is None:
            self.preview.clear()
            self.state_label.setText("")
            return
        section = self._sections.get(r.step.event_id)
        if section is None:
            # Not in the guide: render it alone, so it can still be read.
            alone = render_markdown(
                [r.step], self._wording, self._masker, case_name=self._case_name,
                style=self.guide_style(), first_number=self._numbers.get(r.step.event_id, 1),
            ).sections
            section = alone[0] if alone else None
        self.state_label.setText(self._state_text(r))
        self.state_label.setVisible(bool(self.state_label.text()))
        self._set_preview(section)
        if load_fields:
            self._load_fields(r)

    def _state_text(self, r: ReviewedStep) -> str:
        if r.hidden:
            return tr("Hidden: this step is left out of the guide.")
        if r.empty:
            return tr("The merged edits undo each other, so the guide leaves them out.")
        if r.step.event_id not in self._sections:
            return tr("The plain OpenFOAM guide leaves this FoDE operation out: it changed no file.")
        return ""

    def _set_preview(self, section: RenderedStep | None) -> None:
        if section is None:
            self.preview.clear()
            return
        md = section.markdown
        for src, dest in section.images:
            md = md.replace(f"]({dest})", f"]({QUrl.fromLocalFile(src).toString()})")
        self.preview.setMarkdown(md)
        self._fit_images()

    def _fit_images(self) -> None:
        """Scale pictures wider than the preview down to its width."""
        width = max(100, self.preview.viewport().width() - 24)
        doc = self.preview.document()
        block = doc.begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                frag = it.fragment()
                fmt = frag.charFormat()
                if fmt.isImageFormat():
                    image = fmt.toImageFormat()
                    size = QImageReader(QUrl(image.name()).toLocalFile()).size()
                    if size.isValid() and size.width() > width:
                        image.setWidth(width)
                        image.setHeight(size.height() * width / size.width())
                        cursor = QTextCursor(doc)
                        cursor.setPosition(frag.position())
                        cursor.setPosition(frag.position() + frag.length(), QTextCursor.MoveMode.KeepAnchor)
                        cursor.setCharFormat(image)
                it += 1
            block = block.next()

    def _load_fields(self, r: ReviewedStep) -> None:
        e = self.edits.steps.get(r.step.event_id)
        is_note = isinstance(r.step, NoteStep)
        recorded = self._recorded.get(r.step.event_id)
        self._loading = True
        try:
            self.title_edit.setText(e.title if e else "")
            self.title_edit.setPlaceholderText(self._usual_title(r.step))
            self.comment_edit.setPlainText(e.comment if e else "")
            self.note_label.setVisible(is_note)
            self.note_edit.setVisible(is_note)
            if is_note:
                assert isinstance(r.step, NoteStep)
                self.note_edit.setPlainText(r.step.text)
            self.no_shots_check.setChecked(bool(e and e.no_shots))
            self.no_shots_check.setEnabled(bool(recorded is not None and recorded.shots))
        finally:
            self._loading = False

    def _update_buttons(self, k: int, r: ReviewedStep | None) -> None:
        have = r is not None
        for w in (self.title_edit, self.comment_edit, self.hide_btn, self.add_note_btn):
            w.setEnabled(have)
        self.up_btn.setEnabled(have and k > 0)
        self.down_btn.setEnabled(have and 0 <= k < len(self._reviewed) - 1)
        self.hide_btn.setText(tr("Show") if r is not None and r.hidden else tr("Hide"))
        self.merge_btn.setEnabled(have and next_same_file(self._reviewed, k) is not None)
        self.split_btn.setEnabled(bool(r and r.merged))
        self.remove_note_btn.setEnabled(bool(r and r.added))
        self._update_save_state()

    def _on_step_context_menu(self, pos: QPoint) -> None:
        item = self.list.itemAt(pos)
        row = self.list.row(item) if item is not None else -1
        exec_menu(self._build_step_context_menu(row), self.list.viewport().mapToGlobal(pos))

    def _build_step_context_menu(self, row: int) -> BuiltMenu | None:
        """The step list's right-click menu: the buttons below the list, for
        the step under the pointer. What does not apply to that step is left
        out rather than greyed -- Remove Note appears only on a note added
        here, so a recorded note offers Hide and nothing that looks broken.
        """
        if not 0 <= row < self.list.count():
            return None
        self.list.setCurrentRow(row)        # the buttons' state is now this step's
        builder = MenuBuilder(self)
        if self.up_btn.isEnabled():
            builder.add(self.up_btn.text(), lambda: self.move_current(-1))
        if self.down_btn.isEnabled():
            builder.add(self.down_btn.text(), lambda: self.move_current(1))
        builder.menu.addSeparator()
        builder.add(self.hide_btn.text(), self.toggle_hidden)
        if self.merge_btn.isEnabled():
            builder.add(self.merge_btn.text(), self.merge_current)
        if self.split_btn.isEnabled():
            builder.add(self.split_btn.text(), self.split_current)
        builder.menu.addSeparator()
        builder.add(self.add_note_btn.text(), self._on_add_note)
        if self.remove_note_btn.isEnabled():
            builder.add(self.remove_note_btn.text(), self.remove_current_note)
        return builder.built()

    def _update_save_state(self) -> None:
        changed = self.is_changed()
        self.save_btn.setEnabled(changed)
        self.undo_btn.setEnabled(bool(self._undo))
        self.redo_btn.setEnabled(bool(self._redo))
        self.reset_btn.setEnabled(not self.edits.is_empty())
        if changed:
            self.saved_label.clear()

    # ── undo ────────────────────────────────────────────────────────────────

    def _checkpoint(self, typing: tuple[str, str] | None = None) -> None:
        """Remember the edits before a change. Typing on in the same field adds nothing."""
        if typing is not None and typing == self._typing:
            return
        self._undo.append(copy.deepcopy(self.edits))
        del self._undo[:-_UNDO_DEPTH]
        self._redo.clear()                  # a new change: what was undone stays undone
        self._typing = typing

    def undo(self) -> None:
        self._step_history(self._undo, self._redo)

    def redo(self) -> None:
        self._step_history(self._redo, self._undo)

    def _step_history(self, take: list[LessonEdits], keep: list[LessonEdits]) -> None:
        """Replace the edits with the newest of *take*, keeping the current ones on *keep*."""
        self._flush_typing()
        if not take:
            return
        keep.append(copy.deepcopy(self.edits))
        del keep[:-_UNDO_DEPTH]
        self.edits = take.pop()
        self._typing = None
        self.refresh()
        cur = self._current()
        if cur is not None:
            self._load_fields(cur[1])

    # ── edits from the fields ───────────────────────────────────────────────

    def _on_title_changed(self, text: str) -> None:
        sid = self.current_id()
        if self._loading or sid is None:
            return
        self._checkpoint((sid, "title"))
        self.edits.edit(sid).title = text
        self._update_save_state()
        self._schedule_refresh()

    def _on_comment_changed(self) -> None:
        sid = self.current_id()
        if self._loading or sid is None:
            return
        self._checkpoint((sid, "comment"))
        self.edits.edit(sid).comment = self.comment_edit.toPlainText()
        self._update_save_state()
        self._schedule_refresh()

    def _on_note_changed(self) -> None:
        sid = self.current_id()
        if self._loading or sid is None:
            return
        self._checkpoint((sid, "note"))
        text = self.note_edit.toPlainText()
        added = next((n for n in self.edits.notes if n.id == sid), None)
        if added is not None:
            added.text = text
        else:
            recorded = self._recorded.get(sid)
            same = isinstance(recorded, NoteStep) and recorded.text == text
            self.edits.edit(sid).text = None if same else text
        self._update_save_state()
        self._schedule_refresh()

    def _on_no_shots_toggled(self, on: bool) -> None:
        sid = self.current_id()
        if self._loading or sid is None:
            return
        self._checkpoint()
        self.edits.edit(sid).no_shots = on
        self.refresh()

    # ── edits from the buttons (public, for tests) ──────────────────────────

    def _order(self) -> list[str]:
        return [r.step.event_id for r in self._reviewed]

    def move_current(self, delta: int) -> None:
        cur = self._current()
        if cur is None:
            return
        k = cur[0]
        order = self._order()
        j = k + delta
        if not 0 <= j < len(order):
            return
        self._checkpoint()
        order[k], order[j] = order[j], order[k]
        self.edits.order = order
        self.refresh()

    def toggle_hidden(self) -> None:
        cur = self._current()
        if cur is None:
            return
        self._checkpoint()
        e = self.edits.edit(cur[1].step.event_id)
        e.hidden = not e.hidden
        self.refresh()

    def merge_current(self) -> None:
        cur = self._current()
        if cur is None:
            return
        j = next_same_file(self._reviewed, cur[0])
        if j is None:
            return
        self._checkpoint()
        sid, other = cur[1].step.event_id, self._reviewed[j].step.event_id
        later = self.edits.merges.get(sid, []) + [other] + self.edits.merges.pop(other, [])
        self.edits.merges[sid] = later
        self.refresh()

    def split_current(self) -> None:
        sid = self.current_id()
        if sid is None or sid not in self.edits.merges:
            return
        self._checkpoint()
        del self.edits.merges[sid]
        self.refresh()

    def add_note_after(self, text: str) -> str | None:
        cur = self._current()
        text = text.strip()
        if cur is None or not text:
            return None
        k, r = cur
        self._checkpoint()
        note = AddedNote(id=self.edits.new_note_id(), text=text, time=r.step.time)
        self.edits.notes.append(note)
        order = self._order()
        order.insert(k + 1, note.id)
        self.edits.order = order
        self.refresh()
        self.select(note.id)
        return note.id

    def remove_current_note(self) -> None:
        sid = self.current_id()
        if sid is None or not any(n.id == sid for n in self.edits.notes):
            return
        self._checkpoint()
        row = self.list.currentRow()
        self.edits.notes = [n for n in self.edits.notes if n.id != sid]
        self.edits.steps.pop(sid, None)
        if self.edits.order is not None:
            self.edits.order = [i for i in self.edits.order if i != sid]
        self.refresh()
        # The neighbour, so the fields show a step rather than the removed note.
        if self.list.count():
            self.list.setCurrentRow(min(row, self.list.count() - 1))

    def select(self, step_id: str) -> None:
        for k in range(self.list.count()):
            if self.list.item(k).data(_ID_ROLE) == step_id:
                self.list.setCurrentRow(k)
                return

    def _on_add_note(self) -> None:
        text, ok = QInputDialog.getMultiLineText(self, tr("Add Note"), tr("Note for the guide:"))
        if ok:
            self.add_note_after(text)

    def reset_edits(self) -> None:
        self._checkpoint()
        self.edits = LessonEdits()
        self.refresh()
        cur = self._current()
        if cur is not None:
            self._load_fields(cur[1])

    def _on_reset(self) -> None:
        if self.edits.is_empty():
            return
        answer = QMessageBox.question(
            self, tr("Review Steps"),
            tr("Throw away every edit and show the steps as recorded?"),
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.reset_edits()

    # ── closing ─────────────────────────────────────────────────────────────

    def is_changed(self) -> bool:
        return self.edits.to_json() != self._saved.to_json()

    def save(self) -> bool:
        """Write the edits and stay open. False (after saying why) when they could not be."""
        try:
            save_edits(self._case_dir, self.edits)
        except (LessonWriteRefused, OSError) as e:
            QMessageBox.warning(
                self, tr("Review Steps"), tr("Could not save the edits.\n\n{e}").format(e=e)
            )
            return False
        self._saved = copy.deepcopy(self.edits)
        self.saved_any = True
        self._update_save_state()
        self.saved_label.setText(tr("Saved."))
        return True

    @property
    def case_dir(self) -> str:
        return self._case_dir

    def request_generate(self) -> None:
        """Generate Guide… (the window's button or the menu item): save, then ask the main window."""
        self.raise_()
        self.activateWindow()
        self._on_generate()

    def _on_generate(self) -> None:
        self._flush_typing()
        if self.is_changed() and not self.save():
            return
        self.generate_requested.emit()

    def _flush_typing(self) -> None:
        """Apply text typed in the last moment, still waiting for its refresh."""
        if self._refresh_timer.isActive():
            self.refresh()

    def reject(self) -> None:
        """Close, Esc and the window's close button: ask over unsaved edits."""
        self.close_asking(cancellable=True)

    def close_discarding(self) -> None:
        """Close without a question, dropping unsaved edits (the case is being deleted)."""
        self._refresh_timer.stop()
        super().reject()

    def close_asking(self, *, cancellable: bool) -> bool:
        """Close, first asking Save / Close without Saving (/ Cancel) over unsaved edits.

        False when the user cancelled (or a Save they chose failed and they may
        cancel). Without *cancellable* the window always closes: the caller is
        already on its way (another case is opening).
        """
        self._flush_typing()
        if self.is_changed():
            buttons = QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
            if cancellable:
                buttons |= QMessageBox.StandardButton.Cancel
            answer = QMessageBox.question(
                self, tr("Review Steps"), tr("Save the changes made in this window?"),
                buttons, QMessageBox.StandardButton.Save,
            )
            if answer == QMessageBox.StandardButton.Cancel:
                return False
            if answer == QMessageBox.StandardButton.Save and not self.save() and cancellable:
                return False
        super().reject()
        return True
