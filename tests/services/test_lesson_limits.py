"""The four limitations left after the review pass, each now handled.

* a recording continued into an unrelated case and resumed later compares
  with that case, not with the one it started in;
* a picture the guide cannot read is left out, never a broken link;
* a recorded command's log rewritten by a run typed by hand is a step;
* lesson actions do not nest.
"""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

import pytest

from services.lesson import (
    RESULT_DONE,
    CommandStep,
    LessonRecorder,
    build_steps,
    generate_guide,
    read_lesson_log,
)
from tests.services._lesson_helpers import CONTROL, Clock, Wording, make_case, write

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_T0 = 1_790_000_000.0        # a 2026 clock, so log headers carry a real date


def _start(case: Path, clock: Clock) -> LessonRecorder:
    return LessonRecorder.start(str(case), "CASES", str(case.parent), resume=False, now=clock)


def _types(case: Path) -> list[str]:
    log = read_lesson_log(str(case))
    assert log is not None
    return [type(e).__name__ for e in log.events]


def _log(app: str, started: float, end: bool = True) -> str:
    """A solver log whose header says it started at *started* (local clock, like OpenFOAM)."""
    when = datetime.fromtimestamp(started)
    return (
        f"Exec   : {app}\n"
        f"Date   : {_MONTHS[when.month - 1]} {when.day:02d} {when.year}\n"
        f"Time   : {when:%H:%M:%S}\n"
        "nProcs : 1\n\n" + ("End\n" if end else "")
    )


class TestResumeAfterAnUnrelatedCase:
    def _record_into_other(self, tmp_path: Path) -> tuple[Path, Clock]:
        clock = Clock(_T0)
        a = make_case(tmp_path, "a")
        b = make_case(tmp_path, "b")
        write(b / "system" / "controlDict", CONTROL.replace("endTime 0.5", "endTime 9"))
        write(b / "system" / "fvSchemes", "ddtSchemes { default Euler; }\n")
        rec = _start(a, clock)
        clock.tick()
        rec = rec.move_to(str(b), via="open", source_dir=str(a))
        clock.tick()
        rec.stop()
        return b, clock

    def test_nothing_is_an_outside_edit_on_resume(self, tmp_path):
        b, clock = self._record_into_other(tmp_path)
        clock.tick()
        again = LessonRecorder.start(str(b), "CASES", str(tmp_path), resume=True, now=clock)
        again.stop()
        assert "OutsideEditEvent" not in _types(b)

    def test_a_real_change_while_closed_is_still_seen(self, tmp_path):
        b, clock = self._record_into_other(tmp_path)
        write(b / "system" / "controlDict", CONTROL.replace("endTime 0.5", "endTime 10"))
        clock.tick()
        again = LessonRecorder.start(str(b), "CASES", str(tmp_path), resume=True, now=clock)
        again.stop()
        log = read_lesson_log(str(b))
        assert log is not None
        outside = [e for e in log.events if type(e).__name__ == "OutsideEditEvent"]
        assert [e.rel_path for e in outside] == [os.path.join("system", "controlDict")]
        assert "endTime 9" in (outside[0].before or "")

    def test_the_baseline_travels_with_a_second_switch(self, tmp_path):
        b, clock = self._record_into_other(tmp_path)
        c = make_case(tmp_path, "c")
        rec = LessonRecorder.start(str(b), "CASES", str(tmp_path), resume=True, now=clock)
        rec = rec.move_to(str(c), via="open", source_dir=str(b))
        rec.stop()
        again = LessonRecorder.start(str(c), "CASES", str(tmp_path), resume=True, now=clock)
        again.stop()
        assert "OutsideEditEvent" not in _types(c)

    def test_a_moved_folder_keeps_no_copy(self, tmp_path):
        clock = Clock(_T0)
        a = make_case(tmp_path, "a")
        rec = _start(a, clock)
        moved = tmp_path / "renamed"
        os.rename(a, moved)
        rec.move_to(str(moved), via="moved", source_dir=str(a))
        assert not (moved / ".fode-lesson" / "baselines").exists()


class TestMissingPictures:
    def _note_with_two_shots(self, tmp_path: Path) -> tuple[Path, list[str]]:
        case = make_case(tmp_path)
        rec = _start(case, Clock(_T0))
        note = rec.record_note("Look at this")
        shots = []
        for kind in ("tree", "view"):
            shot = rec.new_shot_path(note, kind)
            Path(shot).write_bytes(b"png")
            rec.attach_shot(note, kind, shot)
            shots.append(shot)
        rec.stop()
        return case, shots

    def test_a_deleted_picture_is_left_out(self, tmp_path):
        case, shots = self._note_with_two_shots(tmp_path)
        os.remove(shots[1])
        out = tmp_path / "guide"
        report = generate_guide(str(case), str(out), Wording())
        text = (out / "guide.md").read_text()
        assert report.missing_images == 1
        assert "-tree.png)" in text and "-view.png" not in text
        assert sorted(os.listdir(out / "images")) == ["step-01-tree.png"]

    @pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0, reason="needs file permissions")
    def test_an_unreadable_picture_is_left_out(self, tmp_path):
        case, shots = self._note_with_two_shots(tmp_path)
        os.chmod(shots[0], 0)
        try:
            out = tmp_path / "guide"
            report = generate_guide(str(case), str(out), Wording())
        finally:
            os.chmod(shots[0], 0o644)
        text = (out / "guide.md").read_text()
        assert report.missing_images == 1
        assert "-tree.png" not in text and "-view.png)" in text


class TestRunTypedByHand:
    def test_a_later_run_of_the_same_log_is_its_own_step(self, tmp_path):
        clock = Clock(_T0)
        case = make_case(tmp_path)
        rec = _start(case, clock)
        sent = clock.tick()
        rec.record_command("blockMesh 2>&1 | tee log.blockMesh")
        write(case / "log.blockMesh", _log("blockMesh", sent + 1))
        clock.tick()
        rec.record_note("the mesh is made")        # a check: the first run is over
        rerun = clock.tick()
        write(case / "log.blockMesh", _log("blockMesh", rerun, end=False))  # typed by hand
        clock.tick()
        rec.record_note("ran it again")
        rec.stop()

        commands = [s for s in build_steps(str(case)) if isinstance(s, CommandStep)]
        assert [c.origin for c in commands] == ["menu", "log"]
        assert commands[0].result == RESULT_DONE         # kept before the log was rewritten
        assert abs(commands[1].time - rerun) <= 1        # dated by its header, not when seen
        assert commands[1].log_name == "log.blockMesh"

    def test_fode_running_it_again_is_no_hand_run(self, tmp_path):
        clock = Clock(_T0)
        case = make_case(tmp_path)
        rec = _start(case, clock)
        sent = clock.tick()
        rec.record_command("blockMesh 2>&1 | tee log.blockMesh")
        write(case / "log.blockMesh", _log("blockMesh", sent + 1))
        again = clock.tick()
        rec.record_command("blockMesh 2>&1 | tee log.blockMesh")
        write(case / "log.blockMesh", _log("blockMesh", again + 1))
        clock.tick()
        rec.record_note("done")
        rec.stop()
        commands = [s for s in build_steps(str(case)) if isinstance(s, CommandStep)]
        assert [c.origin for c in commands] == ["menu", "menu"]

    def test_a_resumed_recorder_remembers_the_run_it_saw(self, tmp_path):
        clock = Clock(_T0)
        case = make_case(tmp_path)
        rec = _start(case, clock)
        sent = clock.tick()
        rec.record_command("blockMesh 2>&1 | tee log.blockMesh")
        write(case / "log.blockMesh", _log("blockMesh", sent + 1))
        clock.tick()
        rec.stop()                                  # captures the finished run's start
        rerun = clock.tick()
        write(case / "log.blockMesh", _log("blockMesh", rerun))
        clock.tick()
        again = LessonRecorder.start(str(case), "CASES", str(tmp_path), resume=True, now=clock)
        again.stop()
        commands = [s for s in build_steps(str(case)) if isinstance(s, CommandStep)]
        assert [c.origin for c in commands] == ["menu", "log"]


def test_actions_do_not_nest(tmp_path):
    rec = _start(make_case(tmp_path), Clock(_T0))
    with rec.action("outer", {}):
        with pytest.raises(RuntimeError):
            rec.begin_action("inner", {})
    with rec.action("next", {}):         # the outer one closed properly
        pass
