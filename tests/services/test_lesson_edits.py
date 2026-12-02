"""Review Steps: the teacher's edits, stored beside the log and applied to the steps."""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from services.lesson import (
    FileEditStep,
    LessonEdits,
    LessonRecorder,
    LessonWriteRefused,
    NoteStep,
    PathMasker,
    ShotRef,
    StepEdit,
    ValueChange,
    apply_edits,
    build_steps,
    generate_guide,
    load_edits,
    next_same_file,
    render_markdown,
    review,
    save_edits,
)
from services.lesson._edits import AddedNote
from services.lesson._layout import edits_path
from tests.services._lesson_helpers import CONTROL, Clock, Wording, make_case, write

END1 = CONTROL.replace("endTime 0.5", "endTime 1")
END2 = CONTROL.replace("endTime 0.5", "endTime 2")
DT = CONTROL.replace("deltaT 0.005", "deltaT 0.001")


def _session(tmp_path: Path, saves: list[tuple[str, str]]) -> tuple[Path, list[str]]:
    """A recording of controlDict saves (before, after), a note between each."""
    case = make_case(tmp_path / "lessons")
    clock = Clock()
    rec = LessonRecorder.start(str(case), "CASES", str(tmp_path / "lessons"), resume=False, now=clock)
    path = case / "system" / "controlDict"
    ids: list[str] = []
    for k, (before, after) in enumerate(saves):
        clock.tick()
        ids.append(rec.record_save(str(path), before, after) or "")
        write(path, after, mtime=clock.t)
        clock.tick()
        ids.append(rec.record_note(f"note {k + 1}"))
    rec.stop()
    return case, ids


def _codes(reviewed):
    return [(r.step.code, r.hidden) for r in reviewed]


class TestReview:
    def test_no_edits_changes_nothing(self, tmp_path):
        case, _ = _session(tmp_path, [(CONTROL, END1)])
        steps = build_steps(str(case))
        assert apply_edits(steps, LessonEdits(), str(case)) == steps

    def test_hide_title_comment_and_note_text(self, tmp_path):
        case, (save, note) = _session(tmp_path, [(CONTROL, END1)])
        edits = LessonEdits()
        edits.edit(save).title = "Run longer"
        edits.edit(save).comment = "One second is enough to see the vortex."
        edits.edit(note).text = "Now look at the tree."
        steps = apply_edits(build_steps(str(case)), edits, str(case))
        assert steps[0].title == "Run longer" and steps[0].comment.startswith("One second")
        assert isinstance(steps[1], NoteStep) and steps[1].text == "Now look at the tree."
        edits.edit(note).hidden = True
        assert len(apply_edits(build_steps(str(case)), edits, str(case))) == 1
        assert _codes(review(build_steps(str(case)), edits, str(case)))[1] == ("note", True)

    def test_order_and_a_step_recorded_later(self, tmp_path):
        case, (s1, n1, s2, n2) = _session(tmp_path, [(CONTROL, END1), (END1, END2)])
        edits = LessonEdits(order=[n2, s1, n1, s2])
        ids = [s.event_id for s in apply_edits(build_steps(str(case)), edits, str(case))]
        assert ids == [n2, s1, n1, s2]
        # Unknown to the saved order: it goes after its nearest earlier step in time.
        edits.order = [s2, s1, n2]
        ids = [s.event_id for s in apply_edits(build_steps(str(case)), edits, str(case))]
        assert ids == [s2, s1, n1, n2]

    def test_merge_two_edits_of_one_file(self, tmp_path):
        case, (s1, _n1, s2, _n2) = _session(tmp_path, [(CONTROL, END1), (END1, END2)])
        edits = LessonEdits(merges={s1: [s2]})
        reviewed = review(build_steps(str(case)), edits, str(case))
        merged = reviewed[0]
        assert merged.merged == (s2,) and len(reviewed) == 3
        (change,) = merged.step.changes
        assert isinstance(change, ValueChange) and (change.old, change.new) == ("0.5", "2")

    def test_merged_edits_that_cancel_out_leave_the_guide(self, tmp_path):
        case, (s1, n1, s2, n2) = _session(tmp_path, [(CONTROL, END1), (END1, CONTROL)])
        edits = LessonEdits(merges={s1: [s2]})
        reviewed = review(build_steps(str(case)), edits, str(case))
        assert reviewed[0].empty and not reviewed[0].in_guide
        assert [s.event_id for s in apply_edits(build_steps(str(case)), edits, str(case))] == [n1, n2]

    def test_merge_ignores_another_file_and_unknown_ids(self, tmp_path):
        case, (s1, n1, *_rest) = _session(tmp_path, [(CONTROL, END1), (END1, DT)])
        edits = LessonEdits(merges={s1: [n1, "gone"]})
        reviewed = review(build_steps(str(case)), edits, str(case))
        assert reviewed[0].merged == () and len(reviewed) == 4

    def test_merge_anchored_on_the_later_edit_keeps_its_place(self, tmp_path):
        case, (s1, n1, s2, n2) = _session(tmp_path, [(CONTROL, END1), (END1, END2)])
        edits = LessonEdits(order=[s2, n1, s1, n2], merges={s2: [s1]})
        reviewed = review(build_steps(str(case)), edits, str(case))
        assert [r.step.event_id for r in reviewed] == [s2, n1, n2]
        (change,) = reviewed[0].step.changes
        assert (change.old, change.new) == ("0.5", "2")

    def test_added_note_and_no_shots(self, tmp_path):
        case, (s1, n1) = _session(tmp_path, [(CONTROL, END1)])
        steps = build_steps(str(case))
        steps[0] = replace(steps[0], shots=(ShotRef(kind="tree", path="/x.png"),))
        edits = LessonEdits(notes=[AddedNote(id="added-note-1", text="Before we start", time=0.0)])
        out = apply_edits(steps, edits, str(case))
        assert out[0].event_id == "added-note-1" and out[0].text == "Before we start"
        assert out[1].shots
        edits.edit(s1).no_shots = True
        assert apply_edits(steps, edits, str(case))[1].shots == ()

    def test_next_same_file(self, tmp_path):
        case, _ = _session(tmp_path, [(CONTROL, END1), (END1, END2)])
        reviewed = review(build_steps(str(case)), LessonEdits(), str(case))
        assert next_same_file(reviewed, 0) == 2
        assert next_same_file(reviewed, 1) is None      # a note
        assert next_same_file(reviewed, 2) is None


class TestStorage:
    def test_round_trip_and_empty_removes_the_file(self, tmp_path):
        case, (s1, n1) = _session(tmp_path, [(CONTROL, END1)])
        edits = LessonEdits(order=[n1, s1], merges={s1: ["x"]})
        edits.edit(s1).title = "Title"
        edits.notes.append(AddedNote(id=edits.new_note_id(), text="hello", time=5.0))
        save_edits(str(case), edits)
        assert load_edits(str(case)) == edits
        save_edits(str(case), LessonEdits())
        assert not Path(edits_path(str(case))).exists()

    def test_unreadable_or_malformed_is_no_edits(self, tmp_path):
        case, _ = _session(tmp_path, [(CONTROL, END1)])
        Path(edits_path(str(case))).write_text("{not json")
        assert load_edits(str(case)).is_empty()
        Path(edits_path(str(case))).write_text(json.dumps(
            {"order": "x", "steps": {"a": 3, "b": {"hidden": 1}}, "notes": [{"text": "no id"}]}
        ))
        edits = load_edits(str(case))
        assert edits.order is None and edits.steps == {"b": StepEdit(hidden=True)} and not edits.notes

    def test_needs_a_recording_and_refuses_a_linked_lesson_dir(self, tmp_path):
        case = make_case(tmp_path)
        with pytest.raises(LessonWriteRefused):
            save_edits(str(case), LessonEdits(order=[]))
        outside = tmp_path / "elsewhere"
        outside.mkdir()
        (case / ".fode-lesson").symlink_to(outside)
        with pytest.raises(LessonWriteRefused):
            save_edits(str(case), LessonEdits(order=[]))
        assert not (outside / "edits.json").exists()


class TestGuide:
    def test_render_title_comment_and_sections(self, tmp_path):
        case, (s1, n1) = _session(tmp_path, [(CONTROL, END1)])
        edits = LessonEdits()
        edits.edit(s1).title = "Run longer"
        edits.edit(s1).comment = f"Files are in {tmp_path}/lessons."
        steps = apply_edits(build_steps(str(case)), edits, str(case))
        res = render_markdown(
            steps, Wording(), PathMasker("CASES", str(tmp_path / "lessons"), "/h"), case_name="c"
        )
        assert "## Step 1: Run longer" in res.markdown
        assert "Files are in $CASES." in res.markdown
        assert [(r.event_id, r.n) for r in res.sections] == [(s1, 1), (n1, 2)]
        assert res.sections[0].heading == "Step 1: Run longer"
        assert res.sections[1].markdown == "## Step 2 (note)\n\nnote 1"

    def test_generate_guide_applies_saved_edits(self, tmp_path):
        case, (s1, n1) = _session(tmp_path, [(CONTROL, END1)])
        edits = LessonEdits()
        edits.edit(n1).hidden = True
        save_edits(str(case), edits)
        report = generate_guide(str(case), str(tmp_path / "out"), Wording(), home="/h", env={})
        assert report.steps == 1
        assert "note 1" not in (tmp_path / "out" / "guide.md").read_text()


def test_preview_numbers_an_outside_edit_from_its_own_place():
    from services.lesson import PathMasker
    step = FileEditStep(event_id="o1", time=5.0, rel_path="system/controlDict", changes=(),
                        outside=True, since=4.0)
    md = render_markdown([step], Wording(), PathMasker("C", "/nowhere", "/h"), case_name="c",
                         first_number=4).markdown
    assert "between step 3 and 4" in md
