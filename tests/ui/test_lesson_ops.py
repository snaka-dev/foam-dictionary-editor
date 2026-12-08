# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Lesson Recording through the real MainWindow: hooks, badge, guide generation."""
from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest
from PySide6.QtWidgets import QMessageBox, QWidget

import ui.mixins._lesson_ops as lesson_ops
from services.lesson import LessonRecorder, LessonWording, build_steps, guide_file_name
from tests.services._lesson_helpers import make_case
from ui.lesson_text import LessonText


class _StubTerminal(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.sent: list[str] = []

    def ensure_directory(self, path) -> bool:
        return True

    def run_command(self, cmd: str) -> None:
        self.sent.append(cmd)

    def cleanup(self) -> None:
        pass


class _FakeStartDialog:
    def __init__(self, case_dir, variable, root, parent=None) -> None:
        self._variable, self._root = variable, root

    def exec(self) -> int:
        return 1

    def variable(self) -> str:
        return "CASES"

    def root(self) -> str:
        return self._root

    def deleteLater(self) -> None:
        pass


def _note_dialog(text: str, picture: str, view_ok: bool = True, tree_ok: bool = True):
    class _Note:
        def __init__(self, parent=None, *, view_enabled, tree_enabled) -> None:
            _Note.enabled = (view_enabled, tree_enabled)

        def exec(self) -> int:
            return 1

        def note_text(self) -> str:
            return text

        def picture(self) -> str:
            return picture

        def deleteLater(self) -> None:
            pass

    return _Note


def _events(case: Path) -> list[dict]:
    lines = (case / ".fode-lesson" / "events.jsonl").read_text().splitlines()
    return [json.loads(line) for line in lines]


@pytest.fixture
def lesson_window(main_window, tmp_path, monkeypatch):
    case = make_case(tmp_path)
    win = main_window
    win._load_case_dir(str(case))
    monkeypatch.setattr(lesson_ops, "LessonStartDialog", _FakeStartDialog)
    return win, case


def _edit_control_dict(win, case: Path, new_text: str) -> None:
    path = str(case / "system" / "controlDict")
    win.load_selected_file(path)
    win.editor_panel.set_text(new_text)
    win._on_user_text_changed()


def test_menu_states(lesson_window):
    win, case = lesson_window
    acts = win._lesson_actions
    assert acts["start"].isEnabled()
    assert not acts["note"].isEnabled() and not acts["stop"].isEnabled()
    assert not acts["generate"].isEnabled() and not acts["review"].isEnabled()
    assert win._lesson_select_changed_action.isChecked()
    win._on_lesson_start()
    assert win._lesson is not None
    assert not acts["start"].isEnabled()
    assert acts["note"].isEnabled() and acts["stop"].isEnabled()
    win._on_lesson_stop()
    assert win._lesson is None
    assert acts["start"].isEnabled() and acts["generate"].isEnabled()
    assert acts["review"].isEnabled()


def test_record_save_command_note_stop(lesson_window, qtbot, monkeypatch):
    win, case = lesson_window
    win.terminal_panel = _StubTerminal()
    win._on_lesson_start()
    assert (case / ".fode-lesson" / "start" / "system" / "controlDict").is_file()

    path = str(case / "system" / "controlDict")
    _edit_control_dict(win, case, Path(path).read_text().replace("endTime 0.5", "endTime 0.7"))
    win.save_file()
    qtbot.wait(700)

    win._run_in_terminal("blockMesh 2>&1 | tee log.blockMesh")
    assert win.terminal_panel.sent == ["blockMesh 2>&1 | tee log.blockMesh"]

    monkeypatch.setattr(lesson_ops, "LessonNoteDialog", _note_dialog("Look here", "tree"))
    win._on_lesson_add_note()
    win._on_lesson_stop()

    kinds = [e["type"] for e in _events(case)]
    assert kinds[0] == "meta"
    for expected in ("save", "command", "note", "shot", "stop"):
        assert expected in kinds
    save = next(e for e in _events(case) if e["type"] == "save")
    assert save["rel_path"] == "system/controlDict"
    shots = list((case / ".fode-lesson" / "shots").glob("*.png"))
    assert shots, "a tree picture was taken"
    steps = build_steps(case.as_posix())
    assert [s.code for s in steps][:3] == ["file_edit", "command", "note"]
    assert steps[0].shots and steps[0].shots[0].kind == "tree"


def test_save_all_files_records_too(lesson_window):
    win, case = lesson_window
    win._on_lesson_start()
    path = case / "system" / "controlDict"
    _edit_control_dict(win, case, path.read_text().replace("deltaT 0.005", "deltaT 0.01"))
    win.save_all_files()
    win._on_lesson_stop()
    assert any(e["type"] == "save" for e in _events(case))


def test_commands_ignored_when_not_recording(lesson_window):
    win, case = lesson_window
    win.terminal_panel = _StubTerminal()
    win._run_in_terminal("blockMesh")
    assert not (case / ".fode-lesson").exists()


def test_recording_stops_on_case_switch_but_not_reload(lesson_window, tmp_path, monkeypatch):
    win, case = lesson_window
    win._on_lesson_start()
    win._load_case_dir(str(case))           # the same case: keeps recording
    assert win._lesson is not None
    other = make_case(tmp_path, "other")
    # a load that did not ask first is asked now; the safe default is Stop
    monkeypatch.setattr(win, "_lesson_confirm_leave", lambda *a, **k: "stop")
    win._load_case_dir(str(other))
    assert win._lesson is None
    assert _events(case)[-1]["type"] == "stop"


def test_recording_stops_on_close_case(lesson_window):
    win, case = lesson_window
    win._on_lesson_start()
    win._close_case()
    assert win._lesson is None


def test_save_survives_a_failing_recorder(lesson_window, monkeypatch):
    win, case = lesson_window
    win._on_lesson_start()

    def boom(*a, **k):
        raise OSError("disk full")

    win._lesson.record_save = boom
    reported: list[str] = []
    monkeypatch.setattr(win, "_lesson_report", lambda e: reported.append(str(e)))
    path = case / "system" / "controlDict"
    new_text = path.read_text().replace("endTime 0.5", "endTime 0.9")
    _edit_control_dict(win, case, new_text)
    win.save_file()
    assert "endTime 0.9" in path.read_text()
    assert reported == ["disk full"]


def test_failed_write_leaves_no_step(lesson_window, monkeypatch):
    """A save whose write fails is no step, and leaves no phantom outside edit behind."""
    win, case = lesson_window
    win._on_lesson_start()

    def refuse(*a, **k):
        raise OSError("read-only file system")

    monkeypatch.setattr("ui.mixins._file_ops.write_foam_file", refuse)
    monkeypatch.setattr(win, "_error", lambda *a, **k: None)
    path = case / "system" / "controlDict"
    _edit_control_dict(win, case, path.read_text().replace("endTime 0.5", "endTime 0.9"))
    win.save_file()
    win._on_lesson_stop()
    kinds = {e["type"] for e in _events(case)}
    assert "save" not in kinds and "outside" not in kinds
    assert build_steps(case.as_posix()) == []


def test_start_over_wipes_and_continue_keeps(lesson_window, monkeypatch):
    win, case = lesson_window
    win._on_lesson_start()
    win._lesson.record_note("first")
    win._on_lesson_stop()
    monkeypatch.setattr(win, "_lesson_ask_existing", lambda: "continue")
    win._on_lesson_start()
    assert any(e["type"] == "note" for e in _events(case))
    win._on_lesson_stop()
    monkeypatch.setattr(win, "_lesson_ask_existing", lambda: "restart")
    win._on_lesson_start()
    assert not any(e["type"] == "note" for e in _events(case))
    win._on_lesson_stop()
    monkeypatch.setattr(win, "_lesson_ask_existing", lambda: None)
    win._on_lesson_start()
    assert win._lesson is None


def test_generate_guide(lesson_window, tmp_path, monkeypatch, qtbot):
    win, case = lesson_window
    win._on_lesson_start()
    path = case / "system" / "controlDict"
    _edit_control_dict(win, case, path.read_text().replace("endTime 0.5", "endTime 0.7"))
    win.save_file()
    qtbot.wait(700)
    win._lesson.record_note("Done")
    win._on_lesson_stop()
    out = tmp_path / "out"
    out.mkdir()
    monkeypatch.setattr(
        lesson_ops.QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(out))
    )
    monkeypatch.setattr(win, "_lesson_show_result", lambda *a, **k: None)
    monkeypatch.setattr(win, "_confirm", lambda *a: True)
    monkeypatch.setattr(win, "_lesson_ask_style", lambda parent=None: "fode")
    win._on_lesson_generate_guide()
    guide = (out / "guide.md").read_text()
    assert "endTime" in guide and "0.7" in guide
    assert str(tmp_path) not in guide
    assert "$CASES" in guide


def test_generate_guide_refuses_inside_case(lesson_window, monkeypatch):
    win, case = lesson_window
    win._on_lesson_start()
    win._on_lesson_stop()
    errors: list[str] = []
    monkeypatch.setattr(win, "_error", lambda title, msg, parent=None: errors.append(msg))
    monkeypatch.setattr(win, "_lesson_ask_style", lambda parent=None: "fode")
    monkeypatch.setattr(
        lesson_ops.QFileDialog, "getExistingDirectory",
        staticmethod(lambda *a, **k: str(case / "system")),
    )
    win._on_lesson_generate_guide()
    assert errors and not (case / "system" / "guide.md").exists()


def test_key_path_resolution(lesson_window):
    win, case = lesson_window
    win.load_selected_file(str(case / "0" / "alpha.water"))
    model = win.state.current_model
    idx = lesson_ops._index_for_key_path(model, "boundaryField.inlet.value")
    assert idx.isValid() and model.data(idx) == "value"
    idx = lesson_ops._index_for_key_path(model, "boundaryField.nope")
    assert model.data(idx) == "boundaryField"


def test_lesson_text_implements_wording():
    text = LessonText()
    for name, member in inspect.getmembers(LessonWording, inspect.isfunction):
        if name.startswith("_"):
            continue
        assert callable(getattr(text, name)), name
    assert text.title("damBreak")
    assert "$CASES" in text.variable_line("CASES")
    assert text.value_change("f", "k", None, "1") and text.value_change("f", "k", "1", None)
    assert text.outside_edit_warning("system/controlDict", 0, 1)
    assert "3" in text.outside_edit_warning("system/controlDict", 3, 4)
    for code in ("done", "failed", "incomplete", "running", "unknown"):
        assert text.command_result(code)
    for kind in ("added", "removed", "changed"):
        assert text.block_change_intro("f", "k", kind)
    assert text.key_explanation("d", "") and text.key_explanation("d", "1")
    assert text.run_command("c", None) and text.run_command("c", "log.c")
    assert text.run_command("c", None, "run_tool:blockMesh") != text.run_command("c", None)
    assert text.screenshot_alt(1, "tree") != text.screenshot_alt(1, "view")


def test_lesson_text_headings():
    from services.lesson import CommandStep, FileEditStep, NoteStep

    text = LessonText()
    edit = FileEditStep(event_id="e1", time=1.0, rel_path="system/controlDict", changes=())
    cmd = CommandStep(event_id="e2", time=2.0, command="blockMesh | tee log.blockMesh",
                      log_name="log.blockMesh", result="done")
    note = NoteStep(event_id="e3", time=3.0, text="x")
    assert text.step_heading(3, edit) == "Step 3: Edit system/controlDict"
    assert text.step_heading(4, cmd) == "Step 4: Run blockMesh"
    assert text.step_heading(5, note) == "Step 5: Note"
    # setFields behind "Restore 0/ first" was headed "Run rm".
    restore = CommandStep(
        event_id="e4", time=4.0, log_name="log.setFields", result="done",
        command="rm -rf 0 && cp -r 0.orig 0 && setFields 2>&1 | tee log.setFields",
    )
    assert text.step_heading(6, restore) == "Step 6: Run setFields"
    chained = CommandStep(event_id="e5", time=5.0, command="cd case && FOO=1 checkMesh",
                          log_name=None, result="done")
    assert text.step_heading(7, chained) == "Step 7: Run checkMesh"


def test_recorder_exists_roundtrip(tmp_path):
    case = make_case(tmp_path)
    assert not LessonRecorder.exists(str(case))


# ── actions, menu keys, styles ────────────────────────────────────────────────

_CONTROL_PLAIN = "FoamFile { version 2.0; format ascii; class dictionary; object controlDict; }\n"


def _png(path: Path) -> Path:
    from PySide6.QtGui import QImage

    image = QImage(4, 4, QImage.Format.Format_RGB32)
    image.fill(0x336699)
    assert image.save(str(path), "PNG")
    return path


def test_add_function_object_is_one_action(lesson_window):
    win, case = lesson_window
    win._on_lesson_start()
    control = case / "system" / "controlDict"
    params = {
        "template": "graphs/singleGraph", "name": "singleGraph",
        "values": {"start": "(0 0 0)"}, "include_func": True,
    }
    ok = win._write_function_object(
        str(case), str(control), control.read_text(), "singleGraph",
        _CONTROL_PLAIN + "type sets;\n", "postProcess", params,
    )
    assert ok
    win._on_lesson_stop()
    events = _events(case)
    assert not any(e["type"] == "outside" for e in events)
    assert any(e["type"] == "action" and e["kind"] == "add_function_object" for e in events)
    steps = build_steps(str(case))
    assert [s.code for s in steps] == ["action"]
    assert {f for f, _ in steps[0].file_changes} == {"system/controlDict", "system/singleGraph"}


def test_action_helper_is_inert_when_not_recording_and_survives_errors(lesson_window, monkeypatch):
    win, case = lesson_window
    with win._lesson_action("file_op", {}) as action_id:
        assert action_id is None
    win._on_lesson_start()
    monkeypatch.setattr(win._lesson, "begin_action", lambda *a, **k: (_ for _ in ()).throw(OSError("x")))
    ran = []
    with win._lesson_action("file_op", {}) as action_id:
        ran.append(action_id)
    assert ran == [None]
    with pytest.raises(ValueError), win._lesson_action("file_op", {}):
        raise ValueError("body")


def test_plot_dialog_signal_records_artifact_and_action(lesson_window, tmp_path):
    win, case = lesson_window
    win._on_lesson_start()
    png = _png(tmp_path / "plot.png")
    settings = {"cases": ["damBreak"], "series": [], "title": "T", "format": "png"}
    win._on_lesson_plot_file_saved("plot_save_image", str(png), settings)
    win._on_lesson_stop()
    steps = build_steps(str(case))
    assert [s.code for s in steps] == ["action"]
    assert steps[0].kind == "plot_save_image" and steps[0].params["title"] == "T"
    assert len(steps[0].artifacts) == 1 and steps[0].artifacts[0].kind == "image"
    assert list((case / ".fode-lesson" / "artifacts").glob("*plot.png"))


def test_plot_dialog_emits_file_saved(qtbot, tmp_path):
    pytest.importorskip("matplotlib")
    from ui.dialogs.plot_results_dialog import PlotResultsDialog

    dialog = PlotResultsDialog(str(tmp_path))
    qtbot.addWidget(dialog)
    got = []
    dialog.file_saved.connect(lambda k, p, s: got.append((k, p, s)))
    dialog._emit_saved("plot_save_image", "/x/plot.png", "png")
    assert got and got[0][0] == "plot_save_image"
    assert set(got[0][2]) >= {"cases", "series", "title", "x_log", "y_log", "size", "format"}


def test_view_image_saved_records_action(lesson_window, tmp_path):
    win, case = lesson_window
    win._on_lesson_start()
    win._lesson_view_image_saved(str(_png(tmp_path / "view.png")))
    win._on_lesson_stop()
    steps = build_steps(str(case))
    assert steps[0].kind == "view_save_image" and steps[0].artifacts


def test_commands_carry_menu_key_and_no_view_shot(lesson_window, monkeypatch):
    win, case = lesson_window
    win.terminal_panel = _StubTerminal()
    win._on_lesson_start()
    taken = []
    monkeypatch.setattr(win, "_lesson_take_view_shot", lambda *a, **k: taken.append(a))
    win._run_in_terminal("blockMesh 2>&1 | tee log.blockMesh", menu="run_tool:blockMesh")
    win._run_in_terminal("./Allrun")
    win._on_lesson_stop()
    commands = [e for e in _events(case) if e["type"] == "command"]
    assert [c.get("menu") for c in commands] == ["run_tool:blockMesh", None]
    assert taken == []


def test_file_op_actions(lesson_window, monkeypatch):
    win, case = lesson_window
    win._on_lesson_start()
    monkeypatch.setattr(win, "_reload_file_list", lambda *a, **k: None)
    backup = win._create_backup(str(case / "system" / "controlDict"))
    assert backup
    win._on_lesson_stop()
    steps = build_steps(str(case))
    assert steps and steps[0].kind == "file_op" and steps[0].params["op"] == "backup"
    assert not any(e["type"] == "outside" for e in _events(case))


def _generate(win, tmp_path, monkeypatch, style):
    out = tmp_path / ("out-" + style)
    out.mkdir()
    monkeypatch.setattr(
        lesson_ops.QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(out))
    )
    monkeypatch.setattr(win, "_lesson_ask_style", lambda parent=None: style)
    monkeypatch.setattr(win, "_lesson_show_result", lambda *a, **k: None)
    monkeypatch.setattr(win, "_confirm", lambda *a: True)
    win._on_lesson_generate_guide()
    return (out / guide_file_name(style)).read_text()


def test_generate_in_both_styles(lesson_window, tmp_path, monkeypatch):
    win, case = lesson_window
    win.terminal_panel = _StubTerminal()
    win._on_lesson_start()
    control = case / "system" / "controlDict"
    win._write_function_object(
        str(case), str(control), control.read_text(), "singleGraph", _CONTROL_PLAIN + "type sets;\n",
        "postProcess",
        {"template": "graphs/singleGraph", "name": "singleGraph", "values": {"start": "(0 0 0)"},
         "include_func": True},
    )
    win._run_in_terminal("postProcess -func singleGraph", menu="post_process")
    win._on_lesson_plot_file_saved(
        "plot_save_image", str(_png(tmp_path / "p.png")),
        {"series": [{"data_set": "postProcessing/singleGraph", "column": "U_x", "x_column": "x",
                     "time": "0.5", "label": ""}], "title": "Profile", "x_log": False, "y_log": True,
         "size": [8.0, 5.0]},
    )
    win._on_lesson_stop()
    fode = _generate(win, tmp_path, monkeypatch, "fode")
    plain = _generate(win, tmp_path, monkeypatch, "openfoam")
    assert "Tools > Add Function Object" in fode and "graphs/singleGraph" in fode
    assert "Tools > Run postProcess" in fode
    assert "Post-process (singleGraph)" in fode and "Post-process (singleGraph)" in plain
    assert "Tools > Plot Results" in fode and "Profile" in fode and "![" in fode
    assert "Tools >" not in plain and "Profile" in plain and "![" in plain
    assert "Add the function object singleGraph" in plain
    assert str(tmp_path) not in fode + plain


def test_lesson_text_every_action_kind_both_styles():
    from services.lesson import ActionStep

    text = LessonText()
    kinds = [
        "add_function_object", "plot_save_image", "plot_export_script", "plot_export_data",
        "plot_save_animation", "plot_save_data_set", "view_save_image", "create_allrun", "file_op",
        "stop_background_run", "something_new",
    ]
    ops = ["create", "backup", "delete", "duplicate", "copy_into_case", "duplicate_dir",
           "delete_dir", "clean_backups", "unknown"]
    cases = [(k, {}) for k in kinds] + [(k, {}) for k in ("stop_background_run",)]
    cases += [("stop_background_run", {"restore": True}), ("view_save_image", {"overlays": ["a"]})]
    cases += [("plot_save_data_set", {"data_set": "probes/p", "time": "0.5", "format": "csv"})]
    cases += [("file_op", {"op": o, "files": ["a/b"]}) for o in ops]
    cases += [("plot_save_image", {"series": [{"data_set": "x|y", "column": "c"}], "title": "t",
                                    "x_label": "a", "x_log": True, "y_label": "b", "size": [1, 2]})]
    for kind, params in cases:
        assert text.action_heading(1, kind, params)
        assert text.action_heading_plain(1, kind, params)
        assert all(isinstance(line, str) and line for line in text.action_lines(kind, params))
        assert isinstance(text.action_lines_plain(kind, params), list)
        assert text.artifact_alt(1, kind, params)
    assert text.artifact_file("a.png") and text.action_files(["a", "b"])
    step = ActionStep(event_id="e", time=1.0, kind="plot_save_image", params={})
    assert text.step_heading(2, step)


def test_post_process_function_detection():
    from ui.lesson_text import post_process_function

    assert post_process_function("postProcess -func probes -latestTime") == "probes"
    assert post_process_function("foamPostProcess -solver fluid") == ""
    assert post_process_function("mpirun -np 4 simpleFoam -postProcess -parallel 2>&1 | tee log.x") == ""
    assert post_process_function("simpleFoam -postProcess -func 'yPlus'") == "yPlus"
    assert post_process_function("simpleFoam") is None


def _label(button) -> str:
    """A button's text without its mnemonic marker. A platform theme may
    give a standard button one (GTK3: "&Cancel"), so tests that pick a
    button by its words compare them this way."""
    return button.text().replace("&", "")


def test_ask_style_buttons(lesson_window, monkeypatch):
    win, _ = lesson_window
    picked = {}

    def fake_exec(self):
        buttons = {_label(b): b for b in self.buttons()}
        picked["texts"] = sorted(buttons)
        self._chosen = buttons[picked["which"]]
        return 0

    monkeypatch.setattr(lesson_ops.QMessageBox, "exec", fake_exec)
    monkeypatch.setattr(lesson_ops.QMessageBox, "clickedButton", lambda self: self._chosen)
    picked["which"] = "Plain OpenFOAM guide (files and commands)"
    assert win._lesson_ask_style() == "openfoam"
    picked["which"] = "FoDE guide (menus and dialogs)"
    assert win._lesson_ask_style() == "fode"
    picked["which"] = "Cancel"
    assert win._lesson_ask_style() is None
    picked["which"] = "Both"
    assert win._lesson_ask_style() == "both"


def test_generate_both_writes_both_guides(lesson_window, tmp_path, monkeypatch):
    win, case = lesson_window
    win._on_lesson_start()
    win._lesson.record_note("Look at the mesh.")
    win._on_lesson_stop()
    out = tmp_path / "both"
    out.mkdir()
    shown: list = []
    monkeypatch.setattr(
        lesson_ops.QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(out))
    )
    monkeypatch.setattr(win, "_lesson_ask_style", lambda parent=None: "both")
    monkeypatch.setattr(
        win, "_lesson_show_result", lambda paths, folder, parent=None, **k: shown.append(paths)
    )
    win._on_lesson_generate_guide()
    assert (out / "guide.md").is_file() and (out / "guide-openfoam.md").is_file()
    assert shown == [[str(out / "guide.md"), str(out / "guide-openfoam.md")]]


def test_plot_settings_name_swap_ranges_grid_legend():
    params = {
        "series": [{"data_set": "postProcessing/singleGraph/line_p_U.xy", "column": "U_x",
                    "x_column": "position", "time": "281", "label": "U_x"}],
        "swap_axes": True, "x_min": 0.0, "x_max": 10.0, "y_min": None, "y_max": 0.05,
        "grid": False, "legend": False, "size": [8.0, 5.0],
    }
    text = LessonText()
    fode = "\n".join(text.action_lines("plot_save_image", params))
    plain = "\n".join(text.action_lines_plain("plot_save_image", params))
    assert '"Swap X and Y" ticked' in fode
    assert "Swap X and Y" not in plain and "vertical axis" in plain
    for md in (fode, plain):
        assert "x range 0.0 to 10.0" in md and "y range up to 0.05" in md
        assert "no grid" in md and "no legend" in md
        assert "position" in md and "281" in md


def test_plot_file_settings_fill_what_the_plot_shows(qtbot, tmp_path):
    """An unset x column, time and label are recorded as the plot draws them."""
    pytest.importorskip("matplotlib")
    from services.plot_data import find_sources
    from services.plot_spec import PlotSpec, Series
    from ui.dialogs.plot_results_dialog import PlotResultsDialog

    for t in ("100", "200"):
        d = tmp_path / "postProcessing" / "graph" / t
        d.mkdir(parents=True)
        (d / "line_p.xy").write_text(f"0 {t}\n1 {t}\n")
    (source,) = [s for s in find_sources(str(tmp_path)) if s.kind == "profile"]
    dialog = PlotResultsDialog(str(tmp_path))
    qtbot.addWidget(dialog)
    spec = PlotSpec(series=[Series(case_dir=str(tmp_path), key=source.key, column="p")],
                    swap_axes=True, grid=False)
    settings = dialog.file_settings(spec, "png")
    (s,) = settings["series"]
    assert s["time"] == "200" and s["x_column"] and s["label"]
    assert settings["swap_axes"] is True and settings["grid"] is False and settings["legend"] is True


# ── leaving the recorded case ─────────────────────────────────────────────────


def _copy_case(src: Path, dst: Path) -> Path:
    import shutil

    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".fode-lesson"))
    return dst


def test_continue_into_a_duplicate(lesson_window, tmp_path, monkeypatch, qtbot):
    win, case = lesson_window
    win._on_lesson_start()
    new = _copy_case(case, tmp_path / "damBreak_L1")
    asked = []
    monkeypatch.setattr(
        win,
        "_lesson_confirm_leave",
        lambda t, via, cancellable: asked.append((via, cancellable)) or "continue",
    )
    monkeypatch.setattr(win, "_confirm", lambda *a: True)
    monkeypatch.setattr(lesson_ops, "LessonStartDialog", _FakeStartDialog)
    win._lesson_begin_switch(str(new), "duplicate", source_dir=str(case), cancellable=False)
    win._load_case_dir(str(new))
    assert asked == [("duplicate", False)]
    assert win._lesson is not None and win._lesson.case_dir == str(new)
    assert not (case / ".fode-lesson").exists()
    assert win._lesson_switch is None
    new_control = new / "system" / "controlDict"
    _edit_control_dict(win, new, new_control.read_text().replace("endTime 0.5", "endTime 0.9"))
    win.save_file()
    qtbot.wait(700)
    win._on_lesson_stop()
    kinds = [e["type"] for e in _events(new)]
    assert "case_switch" in kinds and "save" in kinds
    switch = next(e for e in _events(new) if e["type"] == "case_switch")
    assert switch["via"] == "duplicate"
    for style, needle in (("fode", "Duplicate Case"), ("openfoam", "cp -r")):
        text = _generate(win, tmp_path, monkeypatch, style)
        assert needle in text, style
        assert "damBreak_L1" in text


def test_leave_dialog_buttons_and_defaults(lesson_window, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    win, case = lesson_window
    other = make_case(tmp_path, "other")
    assert win._lesson_confirm_leave(str(other), "open", cancellable=True) == "continue"  # not recording
    win._on_lesson_start()
    assert win._lesson_confirm_leave(str(case), "open", cancellable=True) == "continue"   # the same case

    seen: dict = {}

    def fake_exec(box):
        seen["names"] = [_label(b) for b in box.buttons()]
        seen["default"] = _label(box.defaultButton())
        seen["box"] = box
        return 0

    def ask(via, pick, cancellable=True):
        monkeypatch.setattr(QMessageBox, "exec", fake_exec)
        monkeypatch.setattr(
            QMessageBox, "clickedButton",
            lambda box: next((b for b in box.buttons() if _label(b).startswith(pick)), None),
        )
        return win._lesson_confirm_leave(str(other), via, cancellable=cancellable)

    assert ask("open", "Stop") == "stop"
    assert seen["default"] == "Stop recording"
    assert "Continue recording in other" in seen["names"] and "Cancel" in seen["names"]
    assert ask("duplicate", "Continue") == "continue"
    assert seen["default"] == "Continue recording in other"
    assert ask("open", "Cancel") is None
    assert ask("duplicate", "Cancel", cancellable=False) == "stop"      # no Cancel button to click
    assert "Cancel" not in seen["names"]


def test_stop_choice_ends_the_recording(lesson_window, tmp_path, monkeypatch):
    win, case = lesson_window
    win._on_lesson_start()
    other = make_case(tmp_path, "other")
    monkeypatch.setattr(win, "_lesson_confirm_leave", lambda *a, **k: "stop")
    monkeypatch.setattr(win, "_confirm_open_dir", lambda d: True)
    assert win._lesson_begin_switch(str(other), "open")
    win._load_case_dir(str(other))
    assert win._lesson is None
    assert _events(case)[-1]["type"] == "stop"
    assert not (other / ".fode-lesson").exists()


def test_cancel_on_open_case_keeps_case_and_recording(lesson_window, tmp_path, monkeypatch):
    win, case = lesson_window
    win._on_lesson_start()
    other = make_case(tmp_path, "other")
    import ui.mixins._case_ops as case_ops

    monkeypatch.setattr(
        case_ops.QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(other))
    )
    monkeypatch.setattr(win, "_confirm_discard_if_needed", lambda: True)
    monkeypatch.setattr(win, "_confirm_open_dir", lambda d: True)
    monkeypatch.setattr(win, "_lesson_confirm_leave", lambda *a, **k: None)
    win.open_case()
    assert win.state.current_case_dir == str(case)
    assert win._lesson is not None and win._lesson.case_dir == str(case)


def test_moved_folder_rebinds_without_asking(lesson_window, tmp_path, monkeypatch):
    win, case = lesson_window
    win._on_lesson_start()
    monkeypatch.setattr(
        win, "_lesson_confirm_leave", lambda *a, **k: pytest.fail("must not ask for a moved folder")
    )
    dest = tmp_path / "renamed"
    win._run_case_nav_move(case, dest, "Moved {name}")
    assert win.state.current_case_dir == str(dest)
    assert win._lesson is not None and win._lesson.case_dir == str(dest)
    win._on_lesson_stop()
    switch = next(e for e in _events(dest) if e["type"] == "case_switch")
    assert switch["via"] == "moved"


def test_refused_move_reports_stops_and_keeps_old_recording(lesson_window, tmp_path, monkeypatch):
    win, case = lesson_window
    win._on_lesson_start()
    other = make_case(tmp_path, "other")
    from services.lesson import LessonWriteRefused

    def refuse(self, *a, **k):
        raise LessonWriteRefused("no")

    monkeypatch.setattr(LessonRecorder, "move_to", refuse)
    errors = []
    monkeypatch.setattr(win, "_error", lambda title, text: errors.append(text))
    monkeypatch.setattr(win, "_lesson_confirm_leave", lambda *a, **k: "continue")
    assert win._lesson_begin_switch(str(other), "duplicate", source_dir=str(case), cancellable=False)
    win._load_case_dir(str(other))
    assert win._lesson is None
    assert errors and "stopped" in errors[0]
    assert (case / ".fode-lesson" / "events.jsonl").is_file()
    assert _events(case)[-1]["type"] == "stop"


def test_delete_open_case_mentions_and_stops_recording(lesson_window, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    win, case = lesson_window
    win._on_lesson_start()
    seen: dict = {}

    def fake_exec(box):
        seen["text"] = box.informativeText()
        seen["recording"] = win._lesson is not None
        return 0

    monkeypatch.setattr(QMessageBox, "exec", fake_exec)
    monkeypatch.setattr(QMessageBox, "clickedButton", lambda box: next(
        b for b in box.buttons() if b.text() == "Move to Trash"))
    monkeypatch.setattr(win, "_trash_directory", lambda p: True)
    monkeypatch.setattr(win, "_confirm_discard_if_needed", lambda: True)
    win._on_case_nav_delete_requested(str(case))
    assert "lesson recording" in seen["text"]
    assert seen["recording"]            # still running while the question is open
    assert win._lesson is None          # stopped before the trashing


def test_close_notice_only_when_recording(lesson_window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    win, case = lesson_window
    shown = []
    monkeypatch.setattr(QMessageBox, "exec", lambda box: shown.append(box.text()) or 0)
    win._lesson_close_notice()
    assert shown == []
    win._on_lesson_start()
    win._lesson_close_notice()
    assert len(shown) == 1 and "Start" in shown[0]
    assert win._lesson is None


# ── note pictures ─────────────────────────────────────────────────────────────


def test_note_picture_none_takes_no_shot(lesson_window, monkeypatch):
    win, case = lesson_window
    win._on_lesson_start()
    win.load_selected_file(str(case / "system" / "controlDict"))
    dialog = _note_dialog("Just words", "none")
    monkeypatch.setattr(lesson_ops, "LessonNoteDialog", dialog)
    win._on_lesson_add_note()
    assert any(e["type"] == "note" for e in _events(case))
    assert not any(e["type"] == "shot" for e in _events(case))


def test_note_picture_tree_takes_tree_shot(lesson_window, monkeypatch):
    win, case = lesson_window
    win._on_lesson_start()
    win.load_selected_file(str(case / "system" / "controlDict"))
    monkeypatch.setattr(lesson_ops, "LessonNoteDialog", _note_dialog("See the tree", "tree"))
    win._on_lesson_add_note()
    shots = [e for e in _events(case) if e["type"] == "shot"]
    assert [e["kind"] for e in shots] == ["tree"]


def test_note_dialog_picture_choices(qtbot):
    from ui.dialogs.lesson_note_dialog import LessonNoteDialog

    d = LessonNoteDialog(view_enabled=False, tree_enabled=True)
    qtbot.addWidget(d)
    assert d.picture() == "none"
    d._view.setChecked(True)
    assert d.picture() == "none"        # disabled: cannot be chosen
    d._tree.setChecked(True)
    assert d.picture() == "tree"
    d._text.setPlainText("  hi  ")
    assert d.note_text() == "hi"


# ── viewed steps ──────────────────────────────────────────────────────────────


def _views(case: Path) -> list[dict]:
    return [e for e in _events(case) if e["type"] == "view"]


def test_log_summary_view_recorded_once_when_visible(lesson_window, monkeypatch):
    win, case = lesson_window
    (case / "log.icoFoam").write_text("Time = 0.1\n\nEnd\n")
    win._on_lesson_start()
    win._on_view_log_summary_clicked()
    dialog = win._log_summary_dialog
    assert dialog is not None
    views = _views(case)
    assert len(views) == 1
    assert views[0]["kind"] == "log_summary" and views[0]["params"]["log"] == "log.icoFoam"
    dialog.show_log(str(case / "log.icoFoam"))      # the same log again: deduped
    assert len(_views(case)) == 1
    dialog.hide()
    (case / "log.other").write_text("Time = 0.1\n\nFOAM FATAL ERROR\n")
    dialog.show_log(str(case / "log.other"))        # hidden: not looked at
    assert len(_views(case)) == 1
    win._show_log_summary(str(case / "log.other"))  # shown on that log: one view
    assert [v["params"]["log"] for v in _views(case)] == ["log.icoFoam", "log.other"]


def test_log_summary_caps_the_summary(qtbot, tmp_path):
    from ui.dialogs.log_summary_dialog import _VIEWED_MAX_LINES, _capped

    text = "\n".join(f"line {i}" for i in range(_VIEWED_MAX_LINES + 20))
    capped = _capped(text)
    assert len(capped.splitlines()) == _VIEWED_MAX_LINES + 1
    assert _capped("short") == "short"


def test_log_summary_not_recorded_when_not_recording(lesson_window):
    win, case = lesson_window
    (case / "log.icoFoam").write_text("Time = 0.1\n\nEnd\n")
    win._on_view_log_summary_clicked()
    assert not (case / ".fode-lesson").exists()


def test_check_case_view_recorded(lesson_window):
    win, case = lesson_window
    win._on_lesson_start()
    win._on_check_case_clicked()
    views = _views(case)
    assert len(views) == 1 and views[0]["kind"] == "check_case"
    assert set(views[0]["params"]) == {"findings", "skipped"}
    win._refresh_case_check()                       # unchanged result: deduped
    assert len(_views(case)) == 1


def test_lesson_text_switch_and_view_kinds_both_styles():
    text = LessonText()
    for via in ("duplicate", "save_as", "open", "moved"):
        for style in ("fode", "openfoam"):
            assert text.case_switch_heading(2, via, "a", "b", style).startswith("Step 2")
            lines = text.case_switch_lines(via, "/x/a", "/x/b", style)
            assert lines and all(isinstance(line, str) and line for line in lines)
    assert any("cp -r" in line for line in text.case_switch_lines("duplicate", "/x/a", "/x/b", "openfoam"))
    fode_lines = text.case_switch_lines("duplicate", "/x/a", "/x/b", "fode")
    assert any("Duplicate Case" in line for line in fode_lines)
    log = {"log": "log.icoFoam", "summary": "Courant 0.4", "advice": ["Missing entry: add it"]}
    check = {
        "findings": [{"severity": "Error", "location": "0/U:3", "text": "bad | cell"}],
        "skipped": ["no mesh"],
    }
    for style in ("fode", "openfoam"):
        assert text.view_heading(3, "log_summary", log, style).startswith("Step 3")
        assert text.view_heading(3, "check_case", check, style).startswith("Step 3")
        assert any("icoFoam" in line for line in text.view_lines("log_summary", log, style))
        assert any("Missing entry" in line for line in text.view_lines("log_summary", log, style))
        assert any("| Severity" in line for line in text.view_lines("check_case", check, style))
        clean = text.view_lines("check_case", {}, style)
        assert any("No problems" in line or "passes" in line for line in clean)
        assert text.view_lines("nothing", {}, style)
    assert text.view_block("log_summary", log) == "Courant 0.4"
    assert text.view_block("check_case", check) is None
    assert text.view_block("log_summary", {}) is None


def _recorded_and_stopped(win):
    win._on_lesson_start()
    win._lesson.record_note("first")
    win._on_lesson_stop()


def test_review_steps_opens_one_non_modal_window(lesson_window):
    win, case = lesson_window
    _recorded_and_stopped(win)
    win._on_lesson_review_steps()
    dialog = win._lesson_review_dialog
    assert dialog is not None and dialog.isVisible() and not dialog.isModal()
    assert [s.code for s in dialog._steps] == ["note"] and dialog.case_dir == str(case)
    win._on_lesson_review_steps()                 # again: the same window, raised
    assert win._lesson_review_dialog is dialog
    dialog.list.setCurrentRow(0)
    dialog.toggle_hidden()
    dialog.save()
    dialog.close_asking(cancellable=True)
    assert win._lesson_review_dialog is None
    assert "saved" in win.statusBar().currentMessage()


def test_start_closes_the_review_window_first(lesson_window, answer_message_box):
    win, case = lesson_window
    _recorded_and_stopped(win)
    win._on_lesson_review_steps()
    dialog = win._lesson_review_dialog
    dialog.list.setCurrentRow(0)
    dialog.toggle_hidden()                        # unsaved
    asked = answer_message_box(QMessageBox.StandardButton.Cancel)
    win._on_lesson_start()
    assert asked and win._lesson is None and win._lesson_review_dialog is dialog
    asked.clear()
    answer_message_box(QMessageBox.StandardButton.Discard)
    win._lesson_ask_existing = lambda: "continue"
    win._on_lesson_start()
    assert win._lesson is not None and win._lesson_review_dialog is None
    win._on_lesson_stop()


def test_closing_the_case_closes_the_review_window(lesson_window):
    win, _case = lesson_window
    _recorded_and_stopped(win)
    win._on_lesson_review_steps()
    win._close_case()                             # nothing unsaved: no question
    assert win._lesson_review_dialog is None


def test_menu_generate_guide_goes_through_the_open_window(lesson_window, monkeypatch):
    win, case = lesson_window
    _recorded_and_stopped(win)
    win._on_lesson_review_steps()
    dialog = win._lesson_review_dialog
    dialog.list.setCurrentRow(0)
    dialog.title_edit.setText("Look first")
    parents = []
    monkeypatch.setattr(win, "_lesson_ask_style", lambda parent=None: parents.append(parent))
    win._on_lesson_generate_guide()
    assert parents == [dialog] and not dialog.is_changed()     # saved, then asked over it
    from services.lesson import load_edits
    assert not load_edits(str(case)).is_empty()
    dialog.close_asking(cancellable=False)


_SAMPLING_TEXT = """FoamFile { version 2.0; format ascii; class dictionary; object sampling; }
type sets;
libs (sampling);
sets
{
    gauge { type face; axis xyz; start (0.02 0.20 0.005); end (0.02 0.25 0.005); }
}
"""


def test_a_save_gets_a_3d_picture_only_when_the_drawing_changed(lesson_window):
    win, case = lesson_window
    sampling = case / "system" / "sampling"
    sampling.write_text(_SAMPLING_TEXT)
    path = str(sampling)
    same = _SAMPLING_TEXT.replace("libs (sampling);", "libs (sampling); enabled true;")
    moved = _SAMPLING_TEXT.replace("0.25 0.005", "0.30 0.005")
    assert not win._lesson_view_changed(path, _SAMPLING_TEXT, same)
    assert win._lesson_view_changed(path, _SAMPLING_TEXT, moved)
    assert win._lesson_view_changed(path, None, _SAMPLING_TEXT)          # a new file
    control = str(case / "system" / "controlDict")
    text = (case / "system" / "controlDict").read_text()
    assert not win._lesson_view_changed(control, text, text.replace("0.5", "0.7"))  # no overlay


def test_the_save_hook_skips_the_3d_picture_of_an_unchanged_scene(lesson_window, qtbot, monkeypatch):
    win, case = lesson_window
    win._on_lesson_start()
    taken = []
    monkeypatch.setattr(win, "_lesson_view_changed", lambda *a: False)
    monkeypatch.setattr(win, "_lesson_take_view_shot", lambda *a, **k: taken.append(a))
    path = case / "system" / "controlDict"
    _edit_control_dict(win, case, path.read_text().replace("endTime 0.5", "endTime 0.7"))
    win.save_file()
    qtbot.wait(lesson_ops._VIEW_SHOT_DELAY_MS + 200)
    assert taken == []
    monkeypatch.setattr(win, "_lesson_view_changed", lambda *a: True)
    _edit_control_dict(win, case, path.read_text().replace("endTime 0.7", "endTime 0.9"))
    win.save_file()
    qtbot.wait(lesson_ops._VIEW_SHOT_DELAY_MS + 200)
    assert len(taken) == 1
    win._on_lesson_stop()


def test_a_case_reload_does_not_record_check_case_again(lesson_window):
    win, case = lesson_window
    win._on_lesson_start()
    win._on_check_case_clicked()
    win._lesson.record_note("between")          # so a repeat would not be deduped
    win._load_case_dir(str(case))               # a reload with the window up
    assert len(_views(case)) == 1
    win._on_lesson_stop()


def test_moving_the_open_case_asks_about_review_edits_first(lesson_window, tmp_path, answer_message_box):
    win, case = lesson_window
    win._on_lesson_start()
    win._lesson.record_note("first")
    win._on_lesson_stop()
    win._on_lesson_review_steps()
    dialog = win._lesson_review_dialog
    dialog.list.setCurrentRow(0)
    dialog.toggle_hidden()                      # unsaved
    asked = answer_message_box(QMessageBox.StandardButton.Cancel)
    dest = tmp_path / "moved"
    win._run_case_nav_move(case, dest, "{name}")
    assert asked and not dest.exists() and case.exists()        # Cancel: nothing moved
    answer_message_box(QMessageBox.StandardButton.Save)
    win._run_case_nav_move(case, dest, "{name}")
    assert dest.exists() and win._lesson_review_dialog is None
    from services.lesson import load_edits
    assert not load_edits(str(dest)).is_empty()                 # saved before the move


def test_deleting_the_open_case_drops_review_edits_unasked(lesson_window):
    win, _case = lesson_window
    win._on_lesson_start()
    win._lesson.record_note("first")
    win._on_lesson_stop()
    win._on_lesson_review_steps()
    win._lesson_review_dialog.list.setCurrentRow(0)
    win._lesson_review_dialog.toggle_hidden()
    win._lesson_close_review(cancellable=False, ask=False)     # no question (no stub needed)
    assert win._lesson_review_dialog is None


def test_the_3d_check_parses_the_old_text_only_for_a_drawn_file(lesson_window, monkeypatch):
    win, case = lesson_window
    parsed: list[str] = []
    real = lesson_ops.OpenFoamParser

    class _Counting(real):  # type: ignore[misc, valid-type]
        def __init__(self, text, *a, **k):
            parsed.append(text)
            super().__init__(text, *a, **k)

    monkeypatch.setattr(lesson_ops, "OpenFoamParser", _Counting)
    props = str(case / "constant" / "transportProperties")
    text = (
        "FoamFile { version 2.0; format ascii; class dictionary; object transportProperties; }\n"
        "nu 1e-05;\n"
    )
    new = text.replace("1e-05", "2e-05")
    assert not win._lesson_view_changed(props, text, new)
    assert parsed == [new]                      # not drawn: the old text is never parsed
    script = str(case / "Allrun")
    assert not win._lesson_view_changed(script, "#!/bin/sh\n", "#!/bin/sh\necho\n")
    assert parsed == [new]                      # a script is not parsed at all


def test_choose_returns_the_clicked_key_and_none_for_cancel(main_window, monkeypatch):
    win = main_window
    seen: dict = {}

    def fake_exec(box):
        seen["buttons"] = [b.text() for b in box.buttons()]
        seen["default"] = box.defaultButton().text() if box.defaultButton() else None
        box._chosen = next((b for b in box.buttons() if b.text() == seen.get("click")), None)
        return 0

    monkeypatch.setattr(QMessageBox, "exec", fake_exec)
    monkeypatch.setattr(QMessageBox, "clickedButton", lambda box: box._chosen)
    choices = [
        ("a", "Alpha", QMessageBox.ButtonRole.AcceptRole),
        ("b", "Beta", QMessageBox.ButtonRole.ActionRole),
    ]
    seen["click"] = "Beta"
    assert win._choose("T", "text", choices, default="a") == "b"
    assert seen["default"] == "Alpha"
    assert {"Alpha", "Beta"} <= set(seen["buttons"]) and len(seen["buttons"]) == 3
    seen["click"] = None                        # Escape / Cancel
    from ui.mixins._ui_ops import CHOICE_CANCEL
    assert win._choose("T", "text", choices, default=CHOICE_CANCEL) is None
    assert seen["default"] not in ("Alpha", "Beta")
    assert win._choose("T", "text", choices, cancel=None) is None
    assert len(seen["buttons"]) == 2


def test_the_written_box_says_how_many_pictures_were_left_out(main_window, monkeypatch):
    win = main_window
    texts: list[str] = []
    monkeypatch.setattr(win, "_choose", lambda title, text, *a, **k: texts.append(text))
    win._lesson_show_result(["/x/guide.md"], "/x", missing=2)
    win._lesson_show_result(["/x/guide.md"], "/x")
    assert "2 picture(s)" in texts[0] and "picture" not in texts[1]


def test_a_nested_action_is_reported_and_its_body_still_runs(lesson_window, monkeypatch):
    win, case = lesson_window
    win._on_lesson_start()
    reported: list[BaseException] = []
    monkeypatch.setattr(win, "_lesson_report", reported.append)
    ran = []
    with win._lesson_action("outer", {}) as outer:
        with win._lesson_action("inner", {}) as inner:
            ran.append(inner)
    assert outer is not None and ran == [None]
    assert len(reported) == 1 and isinstance(reported[0], RuntimeError)
    win._on_lesson_stop()
