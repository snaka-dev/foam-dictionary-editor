"""Following the teacher into another case (move_to) and view steps."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from services.lesson import (
    CaseSwitchStep,
    LessonRecorder,
    LessonWriteRefused,
    PathMasker,
    ViewStep,
    build_steps,
    read_lesson_log,
    render_markdown,
)
from tests.services._lesson_helpers import CONTROL, Clock, Wording, make_case, write

NO_LOG = {"read_log_header": lambda *a: None, "step_state": lambda *a: "unknown"}


def _start(case: Path, clock: Clock) -> LessonRecorder:
    return LessonRecorder.start(str(case), "CASES", str(case.parent), resume=False, now=clock)


def _copy(src: Path, dst: Path) -> Path:
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".fode-lesson"))
    return dst


def _types(case: Path) -> list[str]:
    log = read_lesson_log(str(case))
    assert log is not None
    return [type(e).__name__ for e in log.events]


class TestMoveTo:
    def test_duplicate_moves_recording(self, tmp_path):
        clock = Clock()
        case = make_case(tmp_path, "cavity")
        rec = _start(case, clock)
        clock.tick()
        new = _copy(case, tmp_path / "cavity_L1")
        # a difference the copy has must not become an outside edit
        write(new / "system" / "controlDict", CONTROL + "// copy\n")
        rec2 = rec.move_to(str(new), via="duplicate")
        assert not (case / ".fode-lesson").exists()
        assert rec2.case_dir == str(new)
        assert _types(new) == ["CaseSwitchEvent"]
        clock.tick()
        path = new / "system" / "controlDict"
        before = path.read_text()
        path.write_text(before.replace("0.5", "1"))
        assert rec2.record_save(str(path), before, path.read_text())
        assert _types(new) == ["CaseSwitchEvent", "SaveEvent"]
        log = read_lesson_log(str(new))
        assert log is not None and log.events[0].via == "duplicate"
        assert log.events[0].from_dir == str(case) and log.events[0].to_dir == str(new)
        assert log.events[1].rel_path == "system/controlDict"
        steps = build_steps(str(new), **NO_LOG)
        assert [s.code for s in steps] == ["case_switch", "file_edit"]
        assert isinstance(steps[0], CaseSwitchStep)

    def test_refused_target_keeps_old(self, tmp_path):
        clock = Clock()
        case = make_case(tmp_path, "cavity")
        rec = _start(case, clock)
        new = _copy(case, tmp_path / "other")
        (new / ".fode-lesson.moving").mkdir()      # the staging name is taken
        with pytest.raises(LessonWriteRefused):
            rec.move_to(str(new), via="save_as")
        assert LessonRecorder.exists(str(case))
        assert _types(case) == []
        assert not LessonRecorder.exists(str(new))

    def test_other_recording_refuses(self, tmp_path):
        clock = Clock()
        case = make_case(tmp_path, "cavity")
        rec = _start(case, clock)
        new = _copy(case, tmp_path / "other")
        clock.tick()
        _start(new, clock)                          # a different recording (other start time)
        with pytest.raises(LessonWriteRefused):
            rec.move_to(str(new), via="open")
        assert LessonRecorder.exists(str(case))
        assert LessonRecorder.exists(str(new))

    def test_stale_copy_replaced(self, tmp_path):
        clock = Clock()
        case = make_case(tmp_path, "cavity")
        rec = _start(case, clock)
        new = tmp_path / "copy"
        shutil.copytree(case, new)                  # copies .fode-lesson too
        clock.tick()
        rec.record_note("hello")
        rec2 = rec.move_to(str(new), via="save_as")
        assert not (case / ".fode-lesson").exists()
        assert _types(new) == ["NoteEvent", "CaseSwitchEvent"]
        assert rec2.case_dir == str(new)

    def test_moved_folder(self, tmp_path):
        clock = Clock()
        case = make_case(tmp_path, "cavity")
        rec = _start(case, clock)
        rec.record_note("n")
        new = tmp_path / "renamed"
        case.rename(new)
        rec2 = rec.move_to(str(new), via="moved")
        assert _types(new) == ["NoteEvent", "CaseSwitchEvent"]
        log = read_lesson_log(str(new))
        assert log is not None and log.events[1].from_dir == str(case)
        assert rec2.check_outside() == []

    def test_bad_via(self, tmp_path):
        rec = _start(make_case(tmp_path), Clock())
        with pytest.raises(ValueError):
            rec.move_to(str(tmp_path / "x"), via="teleport")

    def test_untracked_recomputed(self, tmp_path, monkeypatch):
        import services.lesson._record as r
        clock = Clock()
        case = make_case(tmp_path, "cavity")
        rec = _start(case, clock)
        new = _copy(case, tmp_path / "n")
        monkeypatch.setattr(r, "MAX_TRACKED_BYTES", 10)
        rec2 = rec.move_to(str(new), via="duplicate")
        write(new / "system" / "controlDict", "x" * 50)
        assert rec2.check_outside() == []

    def test_render(self, tmp_path):
        clock = Clock()
        case = make_case(tmp_path, "cavity")
        rec = _start(case, clock)
        new = _copy(case, tmp_path / "cavity_L1")
        rec.move_to(str(new), via="duplicate")
        steps = build_steps(str(new), **NO_LOG)
        masker = PathMasker("CASES", str(tmp_path), "/nonexistent-home")
        for style in ("fode", "openfoam"):
            md = render_markdown(steps, Wording(), masker, case_name="x", style=style).markdown
            assert "Switch 1: duplicate cavity -> cavity_L1" in md
            assert str(tmp_path) not in md
        assert "cp -r $CASES/cavity $CASES/cavity_L1" in md


class TestView:
    def test_dedupe(self, tmp_path):
        clock = Clock()
        case = make_case(tmp_path)
        rec = _start(case, clock)
        params = {"log": "log.blockMesh", "summary": "ok", "advice": []}
        assert rec.record_view("log_summary", params)
        assert rec.record_view("log_summary", dict(params)) is None
        assert rec.record_view("log_summary", {**params, "summary": "other"})
        path = case / "system" / "controlDict"
        before = path.read_text()
        path.write_text(before + "\n")
        rec.record_save(str(path), before, path.read_text())
        assert rec.record_view("log_summary", {**params, "summary": "other"})
        assert _types(case).count("ViewEvent") == 3

    def test_dedupe_survives_resume(self, tmp_path):
        clock = Clock()
        case = make_case(tmp_path)
        rec = _start(case, clock)
        rec.record_view("check_case", {"findings": [], "skipped": []})
        rec2 = LessonRecorder.start(str(case), "CASES", str(tmp_path), resume=True, now=clock)
        assert rec2.record_view("check_case", {"findings": [], "skipped": []}) is None

    def test_render_both_styles(self, tmp_path):
        clock = Clock()
        case = make_case(tmp_path)
        rec = _start(case, clock)
        vid = rec.record_view("log_summary", {"log": "log.x", "summary": "line ``` 1\nline 2"})
        assert vid
        steps = build_steps(str(case), **NO_LOG)
        assert isinstance(steps[0], ViewStep)
        masker = PathMasker("CASES", str(tmp_path), "/nonexistent-home")
        for style in ("fode", "openfoam"):
            md = render_markdown(steps, Wording(), masker, case_name="x", style=style).markdown
            assert f"## View 1: log_summary ({style})" in md
            assert "Showed log.x." in md
            assert "````\nline ``` 1\nline 2\n````" in md   # the fence outgrows the inner ticks

    def test_old_log_loads(self, tmp_path):
        case = make_case(tmp_path)
        _start(case, Clock()).record_note("n")
        assert [s.code for s in build_steps(str(case), **NO_LOG)] == ["note"]


class TestCommandResultsCaptured:
    """A command's result is read before its log can change under it."""

    def test_rerun_over_same_log_keeps_first_result(self, tmp_path):
        case = make_case(tmp_path)
        clock = Clock()
        rec = _start(case, clock)
        rec.record_command("blockMesh 2>&1 | tee log.blockMesh")
        # The first run failed: the shell had no OpenFOAM loaded.
        (case / "log.blockMesh").write_text("Command 'blockMesh' not found\n")
        rec.record_command("blockMesh 2>&1 | tee log.blockMesh")
        (case / "log.blockMesh").write_text("Exec : blockMesh\nEnd\n")
        rec.stop()
        first, second = [s for s in build_steps(str(case)) if s.code == "command"]
        assert first.result != "done"
        assert second.result == "done"

    def test_results_captured_before_moving(self, tmp_path):
        case = make_case(tmp_path)
        clock = Clock()
        rec = _start(case, clock)
        rec.record_command("blockMesh 2>&1 | tee log.blockMesh")
        (case / "log.blockMesh").write_text("Exec : blockMesh\nEnd\n")
        copy = _copy(case, tmp_path / "copy")
        (copy / "log.blockMesh").write_text("--> FOAM FATAL ERROR: something else\n")
        rec = rec.move_to(str(copy), via="duplicate", source_dir=str(case))
        rec.stop()
        (cmd,) = [s for s in build_steps(str(copy)) if s.code == "command"]
        assert cmd.result == "done"      # read in the case it ran in, not the copy's log
        assert "CommandResultEvent" in _types(copy)
