"""Actions: FoDE operations that write files themselves, their artifacts and both guide styles."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from services.lesson import (
    ActionEndEvent,
    ActionEvent,
    ActionOutputEvent,
    ActionStep,
    ArtifactEvent,
    CommandStep,
    FileCreated,
    LessonRecorder,
    OutsideEditEvent,
    PathMasker,
    build_steps,
    generate_guide,
    parse_log,
    read_lesson_log,
    render_markdown,
)
from tests.services._lesson_helpers import CONTROL, Clock, Wording, make_case, write

SINGLE = "FoamFile { version 2.0; format ascii; class dictionary; object singleGraph; }\ntype sets;\n"
PARAMS = {"template": "graphs/singleGraph", "name": "singleGraph", "include_func": True}


def _start(case: Path, clock: Clock, resume: bool = False) -> LessonRecorder:
    return LessonRecorder.start(str(case), "FOAM_RUN", str(case.parent), resume=resume, now=clock)


def _events(case: Path) -> list:
    log = read_lesson_log(str(case))
    assert log is not None
    return list(log.events)


def _add_function_object(case: Path) -> None:
    write(case / "system" / "singleGraph", SINGLE)
    write(case / "system" / "controlDict", CONTROL + "functions { #includeFunc singleGraph }\n")


def _png(path: Path) -> Path:
    path.write_bytes(b"\x89PNG fake")
    return path


class TestRecording:
    def test_action_groups_its_writes(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        with rec.action("add_function_object", PARAMS):
            _add_function_object(case)
        events = _events(case)
        assert [type(e) for e in events] == [
            ActionEvent, ActionOutputEvent, ActionOutputEvent, ActionEndEvent,
        ]
        assert not any(isinstance(e, OutsideEditEvent) for e in events)
        created = next(e for e in events if isinstance(e, ActionOutputEvent) and e.before is None)
        assert created.rel_path == "system/singleGraph" and created.action_id == events[0].id

    def test_outside_edit_before_begin_stays_separate(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        write(case / "0" / "alpha.water", "changed\n")
        with rec.action("file_op", {}):
            write(case / "system" / "fvSchemes", "x\n")
        events = _events(case)
        assert isinstance(events[0], OutsideEditEvent) and events[0].rel_path == "0/alpha.water"
        assert [type(e) for e in events[1:]] == [ActionEvent, ActionOutputEvent, ActionEndEvent]

    def test_body_raising_still_ends_the_action(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        with pytest.raises(RuntimeError), rec.action("file_op", {}):
            write(case / "system" / "fvSchemes", "x\n")
            raise RuntimeError("boom")
        assert isinstance(_events(case)[-1], ActionEndEvent)
        assert any(isinstance(e, ActionOutputEvent) for e in _events(case))

    def test_no_attribution_while_open(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        aid = rec.begin_action("file_op", {})
        write(case / "system" / "fvSchemes", "x\n")
        assert rec.check_outside() == []
        assert len(rec.end_action(aid)) == 1

    def test_changed_nothing_still_leaves_events(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        with rec.action("file_op", {}):
            pass
        assert [type(e) for e in _events(case)] == [ActionEvent, ActionEndEvent]
        assert build_steps(str(case)) == []

    def test_resume_knows_action_output(self, tmp_path):
        case = make_case(tmp_path)
        clock = Clock()
        rec = _start(case, clock)
        with rec.action("add_function_object", PARAMS):
            _add_function_object(case)
        rec.stop()
        clock.tick()
        rec2 = _start(case, clock, resume=True)
        assert not any(isinstance(e, OutsideEditEvent) for e in _events(case))
        assert rec2.record_note("n") == f"e{len(_events(case))}"   # ids continue

    def test_menu_on_commands_and_old_logs(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        rec.record_command("blockMesh 2>&1 | tee log.blockMesh", menu="run_tool:blockMesh")
        assert _events(case)[0].menu == "run_tool:blockMesh"
        old = json.dumps({"type": "command", "id": "e1", "time": 1.0, "command": "x",
                          "log_name": None, "origin": "menu"})
        ev = parse_log(old).events[0]
        assert ev.menu is None


class TestArtifacts:
    def test_copy_from_outside_the_case(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        src = _png(tmp_path / "plot.png")
        aid = rec.begin_action("plot_save_image", {})
        name = rec.attach_artifact(aid, str(src), "image")
        rec.end_action(aid)
        assert name == f"{aid}-plot.png"
        assert (case / ".fode-lesson" / "artifacts" / name).read_bytes() == src.read_bytes()
        art = next(e for e in _events(case) if isinstance(e, ArtifactEvent))
        assert art.original == str(src) and art.kind == "image" and art.file == name

    def test_same_name_twice_is_unique(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        src = _png(tmp_path / "plot.png")
        aid = rec.begin_action("plot_save_image", {})
        assert rec.attach_artifact(aid, str(src), "image") != rec.attach_artifact(aid, str(src), "image")

    def test_missing_source(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        aid = rec.begin_action("plot_save_image", {})
        assert rec.attach_artifact(aid, str(tmp_path / "nope.png"), "image") is None
        assert not any(isinstance(e, ArtifactEvent) for e in _events(case))

    def test_size_cap(self, tmp_path, monkeypatch):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        monkeypatch.setattr("services.lesson._record.MAX_ARTIFACT_BYTES", 4)
        aid = rec.begin_action("plot_save_image", {})
        assert rec.attach_artifact(aid, str(_png(tmp_path / "big.png")), "image") is None


class TestSteps:
    def test_one_action_step(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        with rec.action("add_function_object", PARAMS):
            _add_function_object(case)
        (step,) = build_steps(str(case))
        assert isinstance(step, ActionStep) and step.code == "action"
        assert step.kind == "add_function_object" and step.params == PARAMS
        assert [f for f, _ in step.file_changes] == ["system/controlDict", "system/singleGraph"] or \
            [f for f, _ in step.file_changes] == ["system/singleGraph", "system/controlDict"]
        created = dict(step.file_changes)["system/singleGraph"]
        assert isinstance(created[0], FileCreated)

    def test_artifact_only_action_is_kept(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        with rec.action("plot_save_image", {"title": "T"}) as aid:
            rec.attach_artifact(aid, str(_png(tmp_path / "p.png")), "image")
        (step,) = build_steps(str(case))
        assert isinstance(step, ActionStep) and step.file_changes == ()
        assert step.artifacts[0].kind == "image" and step.artifacts[0].path.endswith("-p.png")

    def test_command_step_menu(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        rec.record_command("blockMesh", menu="run_tool:blockMesh")
        (step,) = build_steps(str(case), step_state=lambda c, n: "done")
        assert isinstance(step, CommandStep) and step.menu == "run_tool:blockMesh"


def _render(case: Path, tmp_path: Path, style: str):
    steps = build_steps(str(case), step_state=lambda c, n: "done")
    return steps, render_markdown(
        steps, Wording(), PathMasker("C", str(tmp_path), "/h"), case_name="c", style=style
    )


class TestRender:
    def _session(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        with rec.action("add_function_object", PARAMS):
            _add_function_object(case)
        rec.record_command("foo", menu="run_solver")
        with rec.action("plot_save_image", {"title": "Pressure"}) as aid:
            rec.attach_artifact(aid, str(_png(tmp_path / "p.png")), "image")
        with rec.action("plot_export_script", {"title": "Pressure"}) as aid:
            rec.attach_artifact(aid, str(tmp_path / "plot.py"), "file")   # missing: nothing
            (tmp_path / "plot.py").write_text("print(1)\n")
            rec.attach_artifact(aid, str(tmp_path / "plot.py"), "file")
        return case

    def test_fode_style(self, tmp_path):
        case = self._session(tmp_path)
        _, res = _render(case, tmp_path, "fode")
        md = res.markdown
        assert "## Action 1: add_function_object" in md
        assert "FoDE add_function_object with graphs/singleGraph." in md
        assert "Changed system/" in md and "Create" not in md
        assert "Run (run_solver):" in md
        assert "![image of step 3 plot_save_image](images/step-03-1.png)" in md
        assert "Saved file plot.py." in md
        assert [d for _, d in res.images] == ["images/step-03-1.png"]

    def test_openfoam_style(self, tmp_path):
        case = self._session(tmp_path)
        _, res = _render(case, tmp_path, "openfoam")
        md = res.markdown
        assert "## Plain 1: add_function_object" in md
        assert "Create system/singleGraph:" in md and "FoDE" not in md
        assert "Run:" in md and "Run (run_solver)" not in md
        assert "Plain plot_save_image title=Pressure." in md
        assert "![image of step 3 plot_save_image](images/step-03-1.png)" in md
        assert "plot_export_script" not in md and "plot.py" not in md   # omitted entirely
        assert "## Step 4" not in md

    def test_unknown_style(self, tmp_path):
        case = make_case(tmp_path)
        _start(case, Clock())
        with pytest.raises(ValueError):
            render_markdown([], Wording(), PathMasker("C", "/r", "/h"), case_name="c", style="x")
        with pytest.raises(ValueError):
            generate_guide(str(case), str(tmp_path / "o"), Wording(), style="x")

    def test_numbering_skips_omitted_steps(self, tmp_path):
        case = make_case(tmp_path)
        clock = Clock()
        rec = _start(case, clock)
        with rec.action("stop_background_run", {}):
            pass
        with rec.action("plot_export_data", {}) as aid:        # file artifact only: omitted
            (tmp_path / "d.csv").write_text("a\n")
            rec.attach_artifact(aid, str(tmp_path / "d.csv"), "file")
        clock.tick()
        write(case / "system" / "controlDict", CONTROL + "// x\nendTime 9;\n", mtime=1015.0)
        clock.tick()
        rec.record_note("after")
        _, res = _render(case, tmp_path, "openfoam")
        assert "## Step 1 (file_edit)" in res.markdown          # the outside edit is step 1
        assert "WARNING system/controlDict changed between step 0 and 1." in res.markdown
        assert "## Step 2 (note)" in res.markdown

    def test_leak_counts_image_steps(self, tmp_path):
        case = make_case(tmp_path)
        rec = _start(case, Clock())
        with rec.action("plot_save_image", {"title": f"{tmp_path}/x"}) as aid:
            rec.attach_artifact(aid, str(_png(tmp_path / "p.png")), "image")
        steps = build_steps(str(case))
        res = render_markdown(steps, Wording(), PathMasker("C", str(tmp_path), "/h"), case_name="c")
        assert res.leaks == []                                   # Wording shows no path
        class Leaky(Wording):
            def action_lines(self, kind, params):
                return [f"saved {params['title']}"]
        res = render_markdown(steps, Leaky(), PathMasker("C", str(tmp_path), "/h"), case_name="c")
        assert res.leaks == [1] and "$C/x" in res.markdown

    def test_generate_guide_copies_artifact_image(self, tmp_path):
        case = self._session(tmp_path)
        out = tmp_path / "out"
        rep = generate_guide(str(case), str(out), Wording(), home="/h", env={}, style="openfoam")
        assert (out / "images-openfoam" / "step-03-1.png").read_bytes() == b"\x89PNG fake"
        assert rep.guide_path == str(out / "guide-openfoam.md")
        # The FoDE guide goes beside it without touching it.
        fode = generate_guide(str(case), str(out), Wording(), home="/h", env={})
        assert fode.guide_path == str(out / "guide.md")
        assert (out / "guide-openfoam.md").exists() and (out / "images").is_dir()
