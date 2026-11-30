"""Recording: start/resume/wipe, saves, outside edits, command-output attribution."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from services.lesson import (
    CommandOutputEvent,
    LessonRecorder,
    LessonWriteRefused,
    OutsideEditEvent,
    command_log_name,
    read_lesson_log,
)
from tests.services._lesson_helpers import ALPHA, CONTROL, Clock, make_case, write


def _start(case: Path, clock: Clock, resume: bool = False) -> LessonRecorder:
    return LessonRecorder.start(str(case), "FOAM_RUN", str(case.parent), resume=resume, now=clock)


def _events(case: Path) -> list:
    log = read_lesson_log(str(case))
    assert log is not None
    return list(log.events)


class TestStart:
    def test_copies_tracked_files_and_writes_meta(self, tmp_path):
        case = make_case(tmp_path)
        write(case / "log.blockMesh", "x")          # a run log: not tracked
        _start(case, Clock())
        d = case / ".fode-lesson"
        assert (d / "start" / "system" / "controlDict").read_text() == CONTROL
        assert (d / "start" / "0" / "alpha.water").read_text() == ALPHA
        assert not (d / "start" / "log.blockMesh").exists()
        log = read_lesson_log(str(case))
        assert log is not None
        assert log.meta["variable"] == "FOAM_RUN" and log.meta["version"] == 1
        assert log.windows == ((1000.0, None),)

    def test_exists(self, tmp_path):
        case = make_case(tmp_path)
        assert not LessonRecorder.exists(str(case))
        _start(case, Clock())
        assert LessonRecorder.exists(str(case))

    def test_big_file_is_untracked(self, tmp_path, monkeypatch):
        case = make_case(tmp_path)
        monkeypatch.setattr("services.lesson._record.MAX_TRACKED_BYTES", 10)
        rec = _start(case, Clock())
        log = read_lesson_log(str(case))
        assert log is not None and "system/controlDict" in log.meta["untracked"]
        assert rec.record_save(str(case / "system" / "controlDict"), CONTROL, "x") is None

    def test_wipe_removes_only_lesson_dir(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        rec.record_note("hello")
        assert len(_events(case)) == 1
        _start(case, Clock(), resume=False)
        assert _events(case) == []
        assert (case / "system" / "controlDict").exists()

    def test_resume_replays_last_known_text(self, tmp_path):
        case = make_case(tmp_path)
        clock = Clock()
        rec = _start(case, clock)
        path = case / "system" / "controlDict"
        new = CONTROL.replace("0.5", "1")
        rec.record_save(str(path), CONTROL, new)
        path.write_text(new)
        rec.stop()
        clock.tick()
        rec2 = _start(case, clock, resume=True)
        # unchanged since the save: nothing found; ids continue
        assert [type(e).__name__ for e in _events(case)] == ["SaveEvent"]
        nid = rec2.record_note("n")
        assert nid == "e2"
        log = read_lesson_log(str(case))
        assert log is not None and len(log.windows) == 2

    def test_resume_finds_edit_made_while_stopped(self, tmp_path):
        case = make_case(tmp_path)
        clock = Clock()
        rec = _start(case, clock)
        rec.stop()
        write(case / "system" / "controlDict", CONTROL.replace("0.5", "2"))
        clock.tick()
        _start(case, clock, resume=True)
        assert [type(e) for e in _events(case)] == [OutsideEditEvent]


class TestSave:
    def test_before_and_after(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        path = case / "system" / "controlDict"
        eid = rec.record_save(str(path), CONTROL, "new\n")
        ev = _events(case)[0]
        assert ev.id == eid and ev.before == CONTROL and ev.after == "new\n"
        assert ev.rel_path == "system/controlDict"

    def test_new_file_has_no_before(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        rec.record_save(str(case / "system" / "fvSchemes"), None, "x\n")
        assert _events(case)[0].before is None

    def test_unchanged_and_outside_files_are_ignored(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        assert rec.record_save(str(case / "system" / "controlDict"), CONTROL, CONTROL) is None
        assert rec.record_save(str(tmp_path / "elsewhere"), "a", "b") is None
        assert rec.record_save(str(case / "log.x"), "a", "b") is None
        assert _events(case) == []

    def test_outside_edit_found_before_save(self, tmp_path):
        case = make_case(tmp_path)
        clock = Clock()
        rec = _start(case, clock)
        path = case / "system" / "controlDict"
        edited = CONTROL.replace("0.5", "3")
        write(path, edited, mtime=1005.0)
        clock.tick()
        rec.record_save(str(path), edited, edited.replace("3", "4"))
        first, second = _events(case)
        assert isinstance(first, OutsideEditEvent)
        assert first.before == CONTROL and first.after == edited and first.since == 1000.0
        assert second.before == edited

    def test_deleted_file_is_an_outside_edit(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        (case / "0" / "alpha.water").unlink()
        found = rec.check_outside()
        assert isinstance(found[0], OutsideEditEvent) and found[0].after is None

    def test_refuses_when_lesson_dir_is_a_link_out(self, tmp_path):
        case = make_case(tmp_path)
        out = tmp_path / "out"
        out.mkdir()
        (case / ".fode-lesson").symlink_to(out)
        with pytest.raises(LessonWriteRefused):
            _start(case, Clock())
        assert list(out.iterdir()) == []


class TestAttribution:
    def test_log_window_attributes_output(self, tmp_path):
        case = make_case(tmp_path)
        clock = Clock()
        rec = _start(case, clock)
        clock.tick()
        cid = rec.record_command("setFields 2>&1 | tee log.setFields")
        write(case / "0" / "alpha.water", ALPHA.replace("uniform 0", "uniform 1"), mtime=1012.0)
        write(case / "log.setFields", "End\n", mtime=1015.0)
        clock.tick(30)
        found = rec.check_outside()
        assert len(found) == 1 and isinstance(found[0], CommandOutputEvent)
        assert found[0].command_id == cid and found[0].rel_path == "0/alpha.water"

    def test_edit_after_log_window_is_outside(self, tmp_path):
        case = make_case(tmp_path)
        clock = Clock()
        rec = _start(case, clock)
        clock.tick()
        rec.record_command("setFields | tee log.setFields")
        write(case / "log.setFields", "End\n", mtime=1015.0)
        write(case / "0" / "alpha.water", "changed\n", mtime=1500.0)
        found = rec.check_outside()
        assert isinstance(found[0], OutsideEditEvent)

    def test_hand_edit_of_system_during_run_is_outside(self, tmp_path):
        case = make_case(tmp_path)
        clock = Clock()
        rec = _start(case, clock)
        clock.tick()
        rec.record_command("icoFoam | tee log.icoFoam")
        write(case / "system" / "controlDict", "x\n", mtime=1012.0)
        write(case / "log.icoFoam", "End\n", mtime=1500.0)
        assert isinstance(rec.check_outside()[0], OutsideEditEvent)

    def test_logless_command_does_not_claim_system_files(self, tmp_path):
        case = make_case(tmp_path)
        clock = Clock()
        rec = _start(case, clock)
        clock.tick()
        rec.record_command("cp a b")
        write(case / "constant" / "g", "x\n", mtime=1011.0)
        assert isinstance(rec.check_outside()[0], OutsideEditEvent)

    def test_logless_command_gets_the_change(self, tmp_path):
        case = make_case(tmp_path)
        clock = Clock()
        rec = _start(case, clock)
        clock.tick()
        cid = rec.record_command("rm -rf 0 && cp -r 0.orig 0")
        write(case / "0" / "alpha.water", "restored\n", mtime=1011.0)
        found = rec.check_outside()
        assert isinstance(found[0], CommandOutputEvent) and found[0].command_id == cid
        # a later change is nobody's
        write(case / "0" / "alpha.water", "again\n", mtime=1200.0)
        assert isinstance(rec.check_outside()[0], OutsideEditEvent)

    def test_new_listed_file_is_found(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        write(case / "system" / "fvSchemes", "x\n")
        found = rec.check_outside()
        assert isinstance(found[0], OutsideEditEvent) and found[0].before is None

    def test_state_is_updated_so_nothing_repeats(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        write(case / "system" / "controlDict", "x\n")
        assert len(rec.check_outside()) == 1
        assert rec.check_outside() == []


class TestHelpers:
    @pytest.mark.parametrize("cmd, log", [
        ("blockMesh 2>&1 | tee log.blockMesh", "log.blockMesh"),
        ("blockMesh | tee -a log.blockMesh", "log.blockMesh"),
        ("blockMesh > log.blockMesh 2>&1", "log.blockMesh"),
        ("foo | tee ./log.foo", "log.foo"),
        ("cp -r 0.orig 0", None),
        ("blockMesh 2>&1 | tee notalog", None),
    ])
    def test_command_log_name(self, cmd, log):
        assert command_log_name(cmd) == log

    def test_background_form(self):
        from services.background_run import background_command
        cmd = background_command(["setFields"], "log.setFields", "setFields")
        assert command_log_name(cmd) == "log.setFields"

    def test_shot_paths(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        nid = rec.record_note("x")
        p = rec.new_shot_path(nid, "tree")
        assert p.startswith(str(case / ".fode-lesson" / "shots")) and os.path.isdir(os.path.dirname(p))
        Path(p).write_bytes(b"png")
        rec.attach_shot(nid, "tree", p)
        assert _events(case)[-1].file == os.path.basename(p)


def test_size_cap_holds_for_a_file_that_grows(tmp_path, monkeypatch):
    from services.lesson import _record
    monkeypatch.setattr(_record, "MAX_TRACKED_BYTES", 400)
    case = make_case(tmp_path)
    clock = Clock()
    rec = LessonRecorder.start(str(case), "C", str(tmp_path), resume=False, now=clock)
    big = ALPHA + "// " + "x" * 600 + "\n"
    clock.tick()
    path = case / "0" / "alpha.water"
    assert rec.record_save(str(path), ALPHA, big) is None      # a save over the cap
    write(path, big, mtime=clock.t)
    clock.tick()
    rec.record_note("after")
    types = [json.loads(line)["type"] for line in
             (case / ".fode-lesson" / "events.jsonl").read_text().splitlines()]
    assert "outside_edit" not in types and "save" not in types


def test_move_to_keeps_the_old_recording_until_the_end(tmp_path, monkeypatch):
    case = make_case(tmp_path)
    rec = LessonRecorder.start(str(case), "C", str(tmp_path), resume=False)
    rec.record_note("x")
    other = make_case(tmp_path, "copy")

    def refuse(self, *a):
        raise OSError("late failure")

    monkeypatch.setattr(LessonRecorder, "_write_baseline", refuse)
    with pytest.raises(LessonWriteRefused):
        rec.move_to(str(other), via="duplicate")
    assert (case / ".fode-lesson" / "events.jsonl").is_file()
    assert not (other / ".fode-lesson").exists()        # the half-made copy is cleared


def test_a_resumed_recorder_is_in_the_live_ones_state(tmp_path):
    """Recording and replaying go through the same _observe, so they cannot drift."""
    case = make_case(tmp_path)
    clock = Clock()
    rec = LessonRecorder.start(str(case), "C", str(tmp_path), resume=False, now=clock)
    control = case / "system" / "controlDict"
    clock.tick()
    rec.record_save(str(control), CONTROL, CONTROL.replace("0.5", "0.6"))
    write(control, CONTROL.replace("0.5", "0.6"), mtime=clock.t)
    clock.tick()
    rec.record_command("setFields 2>&1 | tee log.setFields")
    write(case / "log.setFields", "End\n", mtime=clock.tick())
    write(case / "0" / "alpha.water", ALPHA.replace("uniform 0", "uniform 1"), mtime=clock.t)
    clock.tick()
    rec.record_view("check_case", {"findings": [], "skipped": []})
    write(case / "system" / "fvSolution", "a 1;\n", mtime=clock.tick())   # outside FoDE
    rec.stop()
    again = LessonRecorder.start(str(case), "C", str(tmp_path), resume=True, now=clock)
    for name in ("_last", "_untracked", "_captured", "_last_time", "_last_view", "_counter"):
        assert getattr(again, name) == getattr(rec, name), name
    assert [c.id for c in again._commands] == [c.id for c in rec._commands]
