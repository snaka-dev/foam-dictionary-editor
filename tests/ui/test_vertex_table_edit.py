# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""A coordinate edited in the 3-D view's vertex table changes that coordinate only.

The handler used to write the whole ``vertices`` list again from the table's
coordinates. Those are scaled, so under ``scale 0.1`` the edited vertex was
written ten times too small; and the rewrite dropped every comment in the list.
"""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from foam.block_mesh_extractor import extract_block_mesh_data

_HEADER = (
    "FoamFile\n{\n    version 2.0;\n    format ascii;\n    class dictionary;\n"
    "    object blockMeshDict;\n}\n"
)
_VERTICES = """vertices
(
    (0 0 0)     // origin
    (1 0 0)
    (1 1 0)
    (0 1 0)
    (0 0 0.1)
    (1 0 0.1)
    (1 1 0.1)
    (0 1 0.3333333333333333)
);
"""
_REST = "\nblocks ( hex (0 1 2 3 4 5 6 7) (20 20 1) simpleGrading (1 1 1) );\nboundary ( );\n"


@pytest.fixture
def open_block_mesh(main_window, tmp_path, monkeypatch):
    def _open(text: str):
        case = tmp_path / "case"
        (case / "system").mkdir(parents=True)
        (case / "constant").mkdir()
        path = case / "system" / "blockMeshDict"
        path.write_text(text)
        win = main_window
        win._load_case_dir(str(case))
        win.load_selected_file(str(path))
        data = extract_block_mesh_data(win.state.current_root)
        panel = MagicMock()
        panel.vertex_count.return_value = len(data.vertices)
        monkeypatch.setattr(win, "block_mesh_panel", panel)
        return win, data

    return _open


def _edit_in_table(win, data, row: int, axis: int, shown_value: float) -> None:
    """What BlockMeshPanel._on_cell_changed emits for a cell typed in metres."""
    win._on_blockmesh_vertices_changed(row, axis, shown_value / (data.scale or 1.0))


def test_edit_under_a_scale_writes_the_unscaled_value(open_block_mesh):
    text = _HEADER + "scale 0.1;\n\n" + _VERTICES + _REST
    win, data = open_block_mesh(text)
    assert data.vertices[2] == pytest.approx([0.1, 0.1, 0.0])

    _edit_in_table(win, data, 2, 0, 0.12)

    assert win.editor_panel.get_text() == text.replace("    (1 1 0)\n", "    (1.2 1 0)\n")
    again = extract_block_mesh_data(win.state.current_root)
    assert again.vertices[2] == pytest.approx([0.12, 0.1, 0.0])
    assert win.state.text_dirty


def test_edit_keeps_comments_and_the_other_vertices_digits(open_block_mesh):
    text = _HEADER + _VERTICES + _REST
    win, data = open_block_mesh(text)

    _edit_in_table(win, data, 1, 1, 0.5)

    out = win.editor_panel.get_text()
    assert out == text.replace("    (1 0 0)\n", "    (1 0.5 0)\n")
    assert "// origin" in out and "0.3333333333333333" in out


def test_edit_is_one_undo_step(open_block_mesh):
    text = _HEADER + _VERTICES + _REST
    win, data = open_block_mesh(text)
    _edit_in_table(win, data, 1, 1, 0.5)
    win._tree_undo()
    assert win.editor_panel.get_text() == text


def test_second_edit_of_the_same_list_still_changes_one_coordinate(open_block_mesh):
    text = _HEADER + _VERTICES + _REST
    win, data = open_block_mesh(text)
    _edit_in_table(win, data, 1, 1, 0.5)
    _edit_in_table(win, data, 3, 2, 2)
    assert win.editor_panel.get_text() == text.replace(
        "    (1 0 0)\n", "    (1 0.5 0)\n"
    ).replace("    (0 1 0)\n", "    (0 1 2)\n")


def test_list_with_a_projected_vertex_is_left_alone(open_block_mesh):
    vertices = _VERTICES.replace("    (1 0 0)\n", "    project (1 0 0) (cylinder)\n")
    text = _HEADER + vertices + _REST
    win, data = open_block_mesh(text)

    _edit_in_table(win, data, 2, 0, 7)

    assert win.editor_panel.get_text() == text
    assert not win.state.text_dirty
