# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Actions that are not a case switch do not drop unsaved edits, and those that
are one ask first.

Add files and Reset File List reloaded the whole case, and "Open the duplicated
case now?" opened the copy, each through ``_load_case_dir`` -- which clears
every buffer -- without the unsaved-changes question.
"""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QDialog

_HEADER = (
    "FoamFile\n{\n    version 2.0;\n    format ascii;\n    class dictionary;\n"
    "    object controlDict;\n}\n"
)
_CONTROL_DICT = _HEADER + "endTime 1;\n"


@pytest.fixture
def case(tmp_path):
    c = tmp_path / "case"
    (c / "system").mkdir(parents=True)
    (c / "constant").mkdir()
    (c / "system" / "controlDict").write_text(_CONTROL_DICT)
    (c / "system" / "extraDict").write_text(_CONTROL_DICT)
    return c


def _type_edit(win, path) -> None:
    win.load_selected_file(str(path))
    cursor = win.editor_panel.editor.document().find("endTime 1")
    assert not cursor.isNull()
    cursor.insertText("endTime 99")
    assert win.state.text_dirty


def _edited(win, path) -> bool:
    return "endTime 99" in win.editor_panel.get_text() and str(path) in win._dirty_paths()


def test_add_files_keeps_unsaved_edits(main_window, case, monkeypatch):
    win = main_window
    win._load_case_dir(str(case))
    control = case / "system" / "controlDict"
    _type_edit(win, control)

    import ui.mixins._file_mgmt_ops as mod

    class _Dialog:
        def __init__(self, *args, **kwargs):
            self.selected_paths = [str(case / "system" / "extraDict")]

        def exec(self):
            return QDialog.DialogCode.Accepted

    monkeypatch.setattr(mod, "AddFilesDialog", _Dialog)
    win._on_add_file_requested(str(case), "system")

    assert _edited(win, control)
    assert win.state.current_file == str(control)
    assert win.file_list_panel.has_file(str(case / "system" / "extraDict"))
    assert "system/extraDict" in win.state.case_files_config.get_extra_files()


def test_reset_file_list_asks_before_dropping_edits(main_window, case, monkeypatch):
    win = main_window
    config = case / ".foam-editor-files.json"
    config.write_text('{"extra_files": ["system/extraDict"]}')
    win._load_case_dir(str(case))
    control = case / "system" / "controlDict"
    _type_edit(win, control)

    asked: list[str] = []

    def confirm(title, message):
        asked.append(title)
        return len(asked) == 1  # yes to the reset, no to discarding the edits

    monkeypatch.setattr(win, "_confirm", confirm)
    win.reset_file_list()

    assert len(asked) == 2
    assert config.exists()
    assert _edited(win, control)


def test_reset_file_list_goes_ahead_with_nothing_unsaved(main_window, case, monkeypatch):
    win = main_window
    config = case / ".foam-editor-files.json"
    config.write_text('{"extra_files": ["system/extraDict"]}')
    win._load_case_dir(str(case))

    asked: list[str] = []
    monkeypatch.setattr(win, "_confirm", lambda title, message: asked.append(title) or True)
    win.reset_file_list()

    assert len(asked) == 1
    assert not config.exists()


@pytest.mark.parametrize("discard", [False, True])
def test_opening_a_duplicate_asks_about_unsaved_edits(
    main_window, case, tmp_path, monkeypatch, discard
):
    win = main_window
    other = tmp_path / "other"
    (other / "system").mkdir(parents=True)
    (other / "system" / "controlDict").write_text(_CONTROL_DICT)
    win._load_case_dir(str(case))
    control = case / "system" / "controlDict"
    _type_edit(win, control)

    monkeypatch.setattr(win, "_confirm", lambda title, message: True)  # "Open it now?"
    asked: list[bool] = []
    monkeypatch.setattr(
        win, "_confirm_discard_if_needed", lambda: asked.append(True) or discard
    )
    dest = tmp_path / "other_copy"
    win._run_duplicate(str(other), dest, True)

    assert dest.is_dir()
    assert asked == [True]
    if discard:
        assert win.state.current_case_dir == str(dest)
    else:
        assert win.state.current_case_dir == str(case)
        assert _edited(win, control)


# ── text typed in a file, then a boundary operation from another file ────────

_FIELD = (
    "FoamFile\n{\n    version 2.0;\n    format ascii;\n    class volVectorField;\n"
    "    object U;\n}\ndimensions [0 1 -1 0 0 0 0];\ninternalField uniform (0 0 0);\n"
    "boundaryField\n{\n    inlet\n    {\n        type fixedValue;\n"
    "        value uniform (1 0 0);\n    }\n    wall\n    {\n        type noSlip;\n    }\n}\n"
)


@pytest.fixture
def field_case(case):
    (case / "0").mkdir()
    (case / "0" / "U").write_text(_FIELD)
    (case / "0" / "p").write_text(_FIELD.replace("object U", "object p"))
    return case


def _type_in_u(win, case, new_text: str) -> str:
    u = str(case / "0" / "U")
    win._load_case_dir(str(case))
    win._reload_boundary_panel()
    win.load_selected_file(u)
    cursor = win.editor_panel.editor.document().find("uniform (0 0 0)")
    assert not cursor.isNull()
    cursor.insertText(new_text)
    assert win.state.unapplied_text
    win.load_selected_file(str(case / "0" / "p"))
    return u


def test_boundary_edit_of_another_file_keeps_its_typed_text(main_window, field_case):
    win = main_window
    u = _type_in_u(win, field_case, "uniform (9 9 9)")

    win._on_patch_delete_requested(u, "wall")

    buffer = win.state.file_buffers[u]
    assert "(9 9 9)" in buffer  # the typing survived
    assert "noSlip" not in buffer  # and the patch was deleted


def test_delete_from_all_keeps_another_files_typed_text(main_window, field_case, monkeypatch):
    win = main_window
    monkeypatch.setattr(win, "_confirm", lambda *args, **kwargs: True)
    u = _type_in_u(win, field_case, "uniform (9 9 9)")

    win._on_patch_delete_all_requested("wall")

    assert "(9 9 9)" in win.state.file_buffers[u]
    assert "noSlip" not in win.state.file_buffers[u]


# ── Reload from Tree ──

def test_reload_from_tree_can_be_undone(main_window, case):
    """One click beside Apply Text to Tree replaced the typed text for good."""
    win = main_window
    win._load_case_dir(str(case))
    control = case / "system" / "controlDict"
    _type_edit(win, control)

    win.reload_text_from_tree()
    assert "endTime 99" not in win.editor_panel.get_text()

    win._tree_undo()
    assert "endTime 99" in win.editor_panel.get_text()
    win.state.file_dirty.clear()
    win.state.text_dirty = False


def test_reload_from_tree_with_nothing_typed_adds_no_undo_step(main_window, case):
    win = main_window
    win._load_case_dir(str(case))
    win.load_selected_file(str(case / "system" / "controlDict"))
    win.reload_text_from_tree()
    assert not win.state.undo.undo_stack


# ── Run setFields: the box that deletes 0/ ──

@pytest.mark.parametrize("has_zero", [False, True])
def test_setfields_restore_is_ticked_only_when_there_is_no_0_to_lose(
    main_window, case, monkeypatch, has_zero
):
    win = main_window
    (case / "0.orig").mkdir()
    if has_zero:
        (case / "0").mkdir()
    win._load_case_dir(str(case))
    monkeypatch.setattr(win, "terminal_panel", object())
    seen = []
    monkeypatch.setattr(
        type(win), "_run_tool_with_options", lambda self, *args: seen.append(args)
    )
    win._on_run_setfields_clicked()

    tool, warning, (_label, command, ticked) = seen[0]
    assert tool == "setFields" and command.startswith("rm -rf 0 ")
    assert ticked is (not has_zero)
    assert ("deletes it" in warning) is has_zero


# ── Delete a directory holding unsaved files; folder operations under a running command ──

def test_delete_directory_names_the_unsaved_files_it_would_drop(main_window, case, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    win = main_window
    (case / "0").mkdir()
    (case / "0.orig").mkdir()
    (case / "0" / "U").write_text(_CONTROL_DICT)
    win._load_case_dir(str(case))
    _type_edit(win, case / "0" / "U")
    asked = []
    monkeypatch.setattr(
        QMessageBox, "warning",
        staticmethod(lambda *args: asked.append(args[2]) or QMessageBox.StandardButton.No),
    )
    win._on_delete_dir_requested(str(case), "0")
    assert len(asked) == 1 and "Unsaved changes in 1 file(s)" in asked[0] and "0/U" in asked[0]
    assert (case / "0" / "U").exists() and _edited(win, case / "0" / "U")


def test_case_folder_is_not_moved_while_the_terminal_runs_a_command(main_window, case, monkeypatch):
    from pathlib import Path

    from PySide6.QtWidgets import QMessageBox

    win = main_window
    win._load_case_dir(str(case))

    class _Busy:
        def running_commands(self):
            return ["interFoam"]

    monkeypatch.setattr(win, "terminal_panel", _Busy())
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *args: shown.append(args[2])))
    assert win._refused_for_background_run(Path(case)) is True
    assert win._refused_for_background_run(Path(case).parent) is True
    assert "interFoam" in shown[0]
    other = case.parent / "other"
    other.mkdir()
    assert win._refused_for_background_run(other) is False


# ── Rename Boundary ──

_P_FIELD = (
    "FoamFile\n{\n    version 2.0;\n    format ascii;\n    class volScalarField;\n    object p;\n}\n"
    "dimensions [0 2 -2 0 0 0 0];\ninternalField uniform 0;\n"
    "boundaryField\n{\n    inlet\n    {\n        type zeroGradient;\n    }\n"
    "    outlet\n    {\n        type zeroGradient;\n    }\n}\n"
)
_MESH_BOUNDARY = (
    "FoamFile\n{\n    version 2.0;\n    format ascii;\n    class polyBoundaryMesh;\n"
    "    object boundary;\n}\n"
    "2\n(\n    inlet\n    {\n        type patch;\n        nFaces 1;\n        startFace 0;\n    }\n"
    "    outlet\n    {\n        type patch;\n        nFaces 1;\n        startFace 1;\n    }\n)\n"
)


def test_rename_boundary_names_the_mesh_and_refuses_an_existing_name(
    main_window, case, monkeypatch
):
    from PySide6.QtWidgets import QDialog, QLabel

    import ui.mixins._boundary_ops as mod

    win = main_window
    (case / "0").mkdir()
    (case / "0" / "p").write_text(_P_FIELD)
    (case / "constant" / "polyMesh").mkdir()
    (case / "constant" / "polyMesh" / "boundary").write_text(_MESH_BOUNDARY)
    win._load_case_dir(str(case))
    seen = {}
    real = mod.RenameBoundaryDialog

    class _Dialog(real):
        def exec(self):
            seen["note"] = " ".join(lab.text() for lab in self.findChildren(QLabel))
            seen["paths"] = [self._list.item(i).data(0x0100) for i in range(self._list.count())]
            self._name_edit.setText("outlet")
            seen["taken_blocks"] = not self._rename_btn.isEnabled()
            self._name_edit.setText("entry")
            seen["free_allows"] = self._rename_btn.isEnabled()
            return QDialog.DialogCode.Rejected

    monkeypatch.setattr(mod, "RenameBoundaryDialog", _Dialog)
    win._on_rename_boundary_by_name("inlet")

    assert str(case / "0" / "p") in seen["paths"]
    assert "constant/polyMesh/boundary" in seen["note"]
    assert seen["taken_blocks"] and seen["free_allows"]
