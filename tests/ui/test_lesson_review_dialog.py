"""Case > Lesson Recording > Review Steps…: the window over services.lesson's edits."""
from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QMessageBox

from services.lesson import (
    LessonEdits,
    LessonRecorder,
    PathMasker,
    build_steps,
    generate_guide,
    load_edits,
)
from tests.services._lesson_helpers import CONTROL, Clock, Wording, make_case, write
from ui.dialogs.lesson_review_dialog import LessonReviewDialog

END1 = CONTROL.replace("endTime 0.5", "endTime 1")
END2 = CONTROL.replace("endTime 0.5", "endTime 2")


@pytest.fixture
def case(tmp_path) -> Path:
    """Save controlDict, a note, save it again, a second note."""
    case = make_case(tmp_path / "lessons")
    clock = Clock()
    rec = LessonRecorder.start(str(case), "CASES", str(tmp_path / "lessons"), resume=False, now=clock)
    path = case / "system" / "controlDict"
    for k, (before, after) in enumerate(((CONTROL, END1), (END1, END2))):
        clock.tick()
        rec.record_save(str(path), before, after)
        write(path, after, mtime=clock.t)
        clock.tick()
        rec.record_note(f"note {k + 1}")
    rec.stop()
    return case


@pytest.fixture
def dialog(case, tmp_path, destroy_widget):
    dlg = LessonReviewDialog(
        str(case), build_steps(str(case)), load_edits(str(case)), Wording(),
        PathMasker("CASES", str(tmp_path / "lessons"), "/h"),
    )
    yield dlg
    destroy_widget(dlg)


def _rows(dlg) -> list[str]:
    return [dlg.list.item(k).text() for k in range(dlg.list.count())]


def test_lists_the_steps_and_previews_the_selected_one(dialog):
    assert _rows(dialog) == [
        "Step 1 (file_edit)", "Step 2 (note)", "Step 3 (file_edit)", "Step 4 (note)",
    ]
    dialog.list.setCurrentRow(1)
    assert "note 1" in dialog.preview.toPlainText()
    assert dialog.merge_btn.isEnabled() is False
    dialog.list.setCurrentRow(0)
    assert dialog.merge_btn.isEnabled() and not dialog.up_btn.isEnabled()


def test_hide_renumbers_and_marks_the_row(dialog):
    dialog.list.setCurrentRow(1)
    dialog.toggle_hidden()
    assert _rows(dialog)[1] == "Hidden: Step 2 (note)"
    assert _rows(dialog)[2] == "Step 2 (file_edit)"
    assert dialog.hide_btn.text() == "Show"
    assert dialog.preview.toPlainText().startswith("Step 2 (note)")   # the number its row shows
    assert "left out" in dialog.state_label.text()
    dialog.toggle_hidden()
    assert _rows(dialog)[1] == "Step 2 (note)"


def test_move_merge_and_split(dialog):
    dialog.list.setCurrentRow(3)
    dialog.move_current(-1)
    assert dialog.current_id() == dialog._reviewed[2].step.event_id
    dialog.list.setCurrentRow(0)
    dialog.merge_current()
    assert _rows(dialog)[0] == "Step 1 (file_edit) (+1 merged)" and len(_rows(dialog)) == 3
    assert "from 0.5 to 2" in dialog.preview.toPlainText()
    dialog.split_current()
    assert len(_rows(dialog)) == 4


def test_heading_comment_and_note_text(dialog):
    dialog.list.setCurrentRow(0)
    assert dialog.title_edit.placeholderText() == "Step 1 (file_edit)"  # no "Step n: " prefix to drop
    dialog.title_edit.setText("Run longer")
    dialog.comment_edit.setPlainText("Long enough to see it settle.")
    dialog.refresh()
    assert _rows(dialog)[0] == "Step 1: Run longer"
    assert "Long enough to see it settle." in dialog.preview.toPlainText()
    dialog.list.setCurrentRow(1)
    assert dialog.note_edit.isVisibleTo(dialog) and dialog.note_edit.toPlainText() == "note 1"
    dialog.note_edit.setPlainText("Now the tree")
    dialog.refresh()
    assert "Now the tree" in dialog.preview.toPlainText()
    # Typing the recorded text back is no edit.
    dialog.note_edit.setPlainText("note 1")
    assert dialog.edits.steps[dialog.current_id()].text is None


def test_add_and_remove_a_note(dialog):
    dialog.list.setCurrentRow(0)
    nid = dialog.add_note_after("Before we run it")
    assert dialog.current_id() == nid and _rows(dialog)[1] == "Step 2 (note)"
    assert dialog.remove_note_btn.isEnabled()
    dialog.remove_current_note()
    assert len(_rows(dialog)) == 4 and not dialog.edits.notes


def _menu(dlg, row) -> dict[str, object]:
    built = dlg._build_step_context_menu(row)
    return {} if built is None else {a.text(): h for a, h in built[1].items()}


def test_the_context_menu_offers_what_applies_to_the_step(dialog):
    """A recorded note cannot be removed -- the recording is never changed --
    so its menu has Hide and no Remove Note; a note added here has both."""
    recorded_note = _rows(dialog).index("Step 2 (note)")
    menu = _menu(dialog, recorded_note)
    assert dialog.list.currentRow() == recorded_note  # the menu is about that row
    assert "Hide" in menu and "Add Note After…" in menu and "Remove Note" not in menu
    assert "Move Up" in menu and "Move Up" not in _menu(dialog, 0)
    assert "Merge with Next Edit" in _menu(dialog, 0) and "Split" not in _menu(dialog, 0)
    assert _menu(dialog, 99) == {}

    dialog.list.setCurrentRow(0)
    dialog.add_note_after("mine")
    menu = _menu(dialog, 1)
    menu["Remove Note"]()
    assert len(_rows(dialog)) == 4 and not dialog.edits.notes


def test_hiding_from_the_context_menu(dialog):
    _menu(dialog, 1)["Hide"]()
    assert "Show" in _menu(dialog, 1)
    assert "recorded note cannot be removed" in dialog.remove_note_btn.toolTip()


def test_removing_a_note_selects_its_neighbour(dialog):
    dialog.list.setCurrentRow(0)
    dialog.add_note_after("temporary")
    dialog.remove_current_note()
    assert dialog.current_id() is not None and not dialog.note_edit.toPlainText() == "temporary"


def test_save_keeps_the_window_open_and_the_guide_uses_it(dialog, case, tmp_path):
    dialog.show()
    dialog.list.setCurrentRow(1)
    dialog.toggle_hidden()
    assert dialog.save_btn.isEnabled()
    assert dialog.save() is True
    assert dialog.isVisible() and dialog.saved_any
    assert not dialog.save_btn.isEnabled() and dialog.saved_label.text() == "Saved."
    assert not load_edits(str(case)).is_empty()
    generate_guide(str(case), str(tmp_path / "out"), Wording(), home="/h", env={})
    assert "note 1" not in (tmp_path / "out" / "guide.md").read_text()
    dialog.toggle_hidden()
    assert dialog.save_btn.isEnabled() and dialog.saved_label.text() == ""


def test_undo_takes_back_one_change_at_a_time(dialog):
    assert not dialog.undo_btn.isEnabled()
    dialog.list.setCurrentRow(1)
    dialog.toggle_hidden()
    dialog.list.setCurrentRow(0)
    dialog.merge_current()
    assert len(_rows(dialog)) == 3
    dialog.undo()
    assert len(_rows(dialog)) == 4 and _rows(dialog)[1].startswith("Hidden:")
    dialog.undo()
    assert _rows(dialog)[1] == "Step 2 (note)" and not dialog.undo_btn.isEnabled()


def test_redo_makes_again_what_undo_took_back(dialog):
    dialog.list.setCurrentRow(1)
    dialog.toggle_hidden()
    dialog.undo()
    assert dialog.redo_btn.isEnabled()
    dialog.redo()
    assert _rows(dialog)[1].startswith("Hidden:") and not dialog.redo_btn.isEnabled()
    dialog.undo()
    dialog.list.setCurrentRow(0)
    dialog.toggle_hidden()                        # a new change: nothing left to redo
    assert not dialog.redo_btn.isEnabled()
    dialog.redo()
    assert _rows(dialog)[1] == "Step 1 (note)"


def test_typing_then_undo_then_redo_brings_the_text_back(dialog):
    dialog.list.setCurrentRow(0)
    dialog.title_edit.setText("Run")
    dialog.undo()
    assert dialog.title_edit.text() == ""
    dialog.redo()
    assert dialog.title_edit.text() == "Run" and _rows(dialog)[0] == "Step 1: Run"


def test_typing_in_one_field_is_one_undo_step(dialog):
    dialog.list.setCurrentRow(0)
    for text in ("R", "Ru", "Run"):
        dialog.title_edit.setText(text)
    dialog.comment_edit.setPlainText("why")
    assert len(dialog._undo) == 2
    dialog.undo()
    assert dialog.comment_edit.toPlainText() == "" and dialog.title_edit.text() == "Run"
    dialog.undo()
    assert dialog.title_edit.text() == "" and _rows(dialog)[0] == "Step 1 (file_edit)"


def test_reset_all_edits_can_be_undone(dialog):
    dialog.list.setCurrentRow(1)
    dialog.toggle_hidden()
    dialog.reset_edits()
    assert dialog.edits.is_empty()
    dialog.undo()
    assert _rows(dialog)[1].startswith("Hidden:")


def test_close_asks_save_discard_cancel(dialog, case, answer_message_box):
    dialog.show()
    dialog.list.setCurrentRow(1)
    dialog.toggle_hidden()
    asked = answer_message_box(QMessageBox.StandardButton.Cancel)
    dialog.reject()
    assert asked and dialog.isVisible()
    answer_message_box(QMessageBox.StandardButton.Save)
    dialog.reject()
    assert not dialog.isVisible() and not load_edits(str(case)).is_empty()


def test_close_discards_and_does_not_ask_when_saved(dialog, case, answer_message_box):
    dialog.show()
    asked = answer_message_box(QMessageBox.StandardButton.Discard)
    dialog.reject()
    assert not asked and not dialog.isVisible()      # nothing to save: no question
    dialog.show()
    dialog.list.setCurrentRow(1)
    dialog.toggle_hidden()
    dialog.reject()
    assert asked and not dialog.isVisible() and load_edits(str(case)).is_empty()


def test_generate_saves_first(dialog, case):
    seen = []
    dialog.generate_requested.connect(lambda: seen.append(load_edits(str(case)).is_empty()))
    dialog.list.setCurrentRow(0)
    dialog.title_edit.setText("Run longer")
    dialog._on_generate()
    assert seen == [False]


def test_plain_style_marks_an_action_it_leaves_out(case, tmp_path, destroy_widget):
    rec = LessonRecorder.start(str(case), "CASES", str(tmp_path / "lessons"), resume=True)
    with rec.action("view_save_image", {}):
        pass
    aid = rec.begin_action("view_save_image", {})
    picture = tmp_path / "x.txt"
    picture.write_text("x")
    rec.attach_artifact(aid, str(picture), "file")
    rec.end_action(aid)
    rec.stop()
    dlg = LessonReviewDialog(
        str(case), build_steps(str(case)), LessonEdits(), Wording(),
        PathMasker("CASES", str(tmp_path / "lessons"), "/h"),
    )
    try:
        dlg.style_combo.setCurrentIndex(1)
        assert _rows(dlg)[-1].startswith("Not in this guide:")
        dlg.list.setCurrentRow(dlg.list.count() - 1)
        assert "changed no file" in dlg.state_label.text()
    finally:
        destroy_widget(dlg)
