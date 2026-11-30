"""Steps: change detection, schema info, log-only commands, shots."""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from foam.utils import is_log_filename  # noqa: F401  (documents which names are logs)
from services.allrun_create import LogHeader
from services.lesson import (
    BlockChange,
    CommandStep,
    FileCreated,
    FileDeleted,
    FileEditStep,
    LessonRecorder,
    NoteStep,
    TextDiff,
    ValueChange,
    build_steps,
    diff_changes,
)
from tests.services._lesson_helpers import CONTROL, Clock, make_case, write

PISO = "PISO\n{\n    nCorrectors 2;\n    nNonOrthogonalCorrectors 0;\n}\n"
BASE = "FoamFile { version 2.0; format ascii; class dictionary; object fvSolution; }\n"


def _kinds(changes):
    return [(type(c).__name__, getattr(c, "key_path", None)) for c in changes]


class TestDiffChanges:
    def test_value_change(self):
        ch = diff_changes("system/fvSolution", BASE + PISO, BASE + PISO.replace("2", "3"))
        assert len(ch) == 1 and isinstance(ch[0], ValueChange)
        assert (ch[0].key_path, ch[0].old, ch[0].new) == ("PISO.nCorrectors", "2", "3")

    def test_top_level_value_and_schema(self):
        ch = diff_changes(
            "system/controlDict", CONTROL, CONTROL.replace("endTime 0.5", "endTime 1")
        )
        assert isinstance(ch[0], ValueChange)
        assert (ch[0].key_path, ch[0].old, ch[0].new) == ("endTime", "0.5", "1")
        assert "stops" in ch[0].description

    def test_added_and_removed_keys(self):
        swapped = PISO.replace("    nNonOrthogonalCorrectors 0;\n", "    pRefCell 0;\n")
        ch = diff_changes("x", BASE + PISO, BASE + swapped)
        got = {(c.key_path, c.old, c.new) for c in ch if isinstance(c, ValueChange)}
        assert got == {("PISO.pRefCell", None, "0"), ("PISO.nNonOrthogonalCorrectors", "0", None)}

    def test_block_added_removed(self):
        added = diff_changes("x", BASE, BASE + PISO)
        assert isinstance(added[0], BlockChange)
        assert added[0].before is None and "nCorrectors" in (added[0].after or "")
        removed = diff_changes("x", BASE + PISO, BASE)
        assert isinstance(removed[0], BlockChange) and removed[0].after is None

    def test_few_list_items_are_reported_per_item(self):
        pts = "".join(f"    ({i} 0 0)\n" for i in range(8))
        before = BASE + f"vertices\n(\n{pts});\n"
        after = before.replace("(4 0 0)", "(4.5 0 0)")
        ch = diff_changes("system/blockMeshDict", before, after)
        assert len(ch) == 1 and isinstance(ch[0], ValueChange)
        assert (ch[0].key_path, ch[0].old, ch[0].new) == ("vertices[4]", "(4 0 0)", "(4.5 0 0)")

    def test_many_list_items_become_a_block(self):
        pts = "".join(f"    ({i} 0 0)\n" for i in range(8))
        before = BASE + f"vertices\n(\n{pts});\n"
        after = before.replace(" 0 0)", " 1 0)")
        ch = diff_changes("system/blockMeshDict", before, after)
        assert len(ch) == 1 and isinstance(ch[0], BlockChange)

    def test_long_scalar_list_is_per_item_or_block(self):
        before = BASE + "other (" + " ".join(str(i) for i in range(40)) + ");\n"
        after = before.replace(" 7 ", " 70 ")
        ch = diff_changes("x", before, after)
        assert [(c.key_path, c.old, c.new) for c in ch] == [("other[7]", "7", "70")]

    def test_long_value_becomes_block(self):
        long = "a" * 80
        ch = diff_changes("x", BASE + 'k "a";\n', BASE + f'k "{long}";\n')
        assert isinstance(ch[0], BlockChange)

    def test_big_block_is_truncated(self):
        body = "".join(f"    k{i} {i};\n" for i in range(100))
        ch = diff_changes("x", BASE, BASE + "big\n{\n" + body + "}\n")
        assert isinstance(ch[0], BlockChange) and ch[0].truncated
        assert len((ch[0].after or "").splitlines()) == 30

    def test_created_and_deleted(self):
        c = diff_changes("x", None, "a\nb\n")
        assert isinstance(c[0], FileCreated) and c[0].text == "a\nb"
        assert isinstance(diff_changes("x", "a", None)[0], FileDeleted)

    def test_script_falls_back_to_text_diff(self):
        ch = diff_changes("Allrun", "#!/bin/sh\nblockMesh\n", "#!/bin/sh\nblockMesh\nsetFields\n")
        assert isinstance(ch[0], TextDiff) and "+setFields" in ch[0].lines

    def test_comment_only_change_falls_back(self):
        ch = diff_changes("x", BASE + PISO, BASE + "// note\n" + PISO)
        assert isinstance(ch[0], TextDiff)

    def test_no_change(self):
        assert diff_changes("x", "a", "a") == ()


def _header(app: str, when: datetime) -> LogHeader:
    return LogHeader(log=f"log.{app}", app=app, args=(), nprocs=1, started=when)


class TestBuildSteps:
    def test_empty_without_recording(self, tmp_path):
        assert build_steps(str(make_case(tmp_path))) == []

    def test_session(self, tmp_path):
        case = make_case(tmp_path)
        clock = Clock()
        rec = LessonRecorder.start(str(case), "CASES", str(tmp_path), resume=False, now=clock)
        clock.tick()
        path = case / "system" / "controlDict"
        sid = rec.record_save(str(path), CONTROL, CONTROL.replace("0.5", "1"))
        write(path, CONTROL.replace("0.5", "1"), mtime=1010.0)
        clock.tick()
        cid = rec.record_command("blockMesh 2>&1 | tee log.blockMesh")
        write(case / "log.blockMesh", "End\n", mtime=1025.0)
        clock.tick()
        rec.record_note("Look at the mesh")
        shot = rec.new_shot_path(sid, "tree")
        Path(shot).write_bytes(b"png")
        rec.attach_shot(sid, "tree", shot)
        steps = build_steps(str(case), step_state=lambda d, log: "done")
        assert [type(s) for s in steps] == [FileEditStep, CommandStep, NoteStep]
        assert steps[0].event_id == sid and steps[0].shots[0].path == shot
        assert steps[1].event_id == cid and steps[1].result == "done"

    def test_log_only_commands_are_merged(self, tmp_path):
        case = make_case(tmp_path)
        clock = Clock(datetime(2026, 11, 20, 10, 0, 0).timestamp())
        rec = LessonRecorder.start(str(case), "CASES", str(tmp_path), resume=False, now=clock)
        clock.tick()
        rec.record_command("blockMesh 2>&1 | tee log.blockMesh")
        for name in ("log.blockMesh", "log.topoSet", "log.before"):
            write(case / name, "x")
        times = {
            "log.topoSet": datetime(2026, 11, 20, 10, 0, 30),
            "log.before": datetime(2026, 11, 20, 9, 0, 0),
            "log.blockMesh": datetime(2026, 11, 20, 10, 0, 10),
        }
        steps = build_steps(
            str(case),
            read_log_header=lambda d, n: _header(n.removeprefix("log."), times[n]),
            step_state=lambda d, log: "failed",
        )
        assert [s.log_name for s in steps if isinstance(s, CommandStep)] == ["log.blockMesh", "log.topoSet"]
        extra = steps[-1]
        assert isinstance(extra, CommandStep) and extra.origin == "log" and extra.command == "topoSet"

    def test_outside_edit_and_command_output(self, tmp_path):
        case = make_case(tmp_path)
        clock = Clock()
        rec = LessonRecorder.start(str(case), "CASES", str(tmp_path), resume=False, now=clock)
        clock.tick()
        rec.record_command("setFields | tee log.setFields")
        write(case / "0" / "alpha.water", "internalField uniform 1;\n", mtime=1012.0)
        write(case / "log.setFields", "End\n", mtime=1015.0)
        clock.tick(100)
        write(case / "system" / "controlDict", CONTROL.replace("0.5", "9"), mtime=1100.0)
        rec.stop()
        steps = build_steps(str(case), step_state=lambda d, log: "done")
        cmd = next(s for s in steps if isinstance(s, CommandStep))
        assert cmd.wrote_files == ("0/alpha.water",)
        out = [s for s in steps if isinstance(s, FileEditStep)]
        assert len(out) == 1 and out[0].outside and out[0].since == 1010.0
        assert out[0].shots == ()

    def test_default_state_reads_log(self, tmp_path):
        case = make_case(tmp_path)
        clock = Clock()
        rec = LessonRecorder.start(str(case), "CASES", str(tmp_path), resume=False, now=clock)
        rec.record_command("a | tee log.a")
        rec.record_command("b | tee log.b")
        rec.record_command("c")
        write(case / "log.a", "ok\nEnd\n")
        write(case / "log.b", "--> FOAM FATAL ERROR\n")
        assert [s.result for s in build_steps(str(case))] == ["done", "failed", "unknown"]
        assert os.path.exists(case / ".fode-lesson")
