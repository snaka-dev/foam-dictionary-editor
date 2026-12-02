# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""The cases ▾ overlay: related cases' block meshes in the 3-D view.

State and plumbing only -- which meshes reach the panel and the renderer, and
when. The drawing itself needs a real X display and is checked by hand, as
with everything else in this panel.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from foam.related_mesh import RelatedMesh
from ui.panels import block_mesh_panel
from ui.panels.block_mesh_panel import BlockMeshPanel
from ui.panels.block_mesh_renderer import _RELATED_MESH_COLORS, BlockMeshRenderer, RenderSettings

pytestmark = pytest.mark.skipif(
    not block_mesh_panel._PYVISTA_OK, reason="pyvista/pyvistaqt not installed"
)

ROOT = Path(__file__).resolve().parents[2]
CUBE = [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]]


def _mesh(label: str, kind: str = "mesh donor", overset: bool = True) -> RelatedMesh:
    faces = [[0, 4, 7, 3]] if overset else []
    return RelatedMesh(label, kind, f"/x/{label}/system/blockMeshDict",
                       [list(map(float, v)) for v in CUBE], [list(range(8))], faces)


@pytest.fixture
def panel(qapp, destroy_widget):
    p = BlockMeshPanel()
    yield p
    p.shutdown()
    destroy_widget(p)


class TestPanel:
    def test_one_row_and_one_colour_per_case(self, panel):
        panel.set_related_meshes([_mesh("overset-1"), _mesh("overset-2")])
        assert [a.text() for a in panel._related.shape_actions] == [
            "overset-1  ·  mesh donor", "overset-2  ·  mesh donor",
        ]
        assert [m.color for m in panel._related.shapes] == list(_RELATED_MESH_COLORS[:2])
        assert panel.visible_overlay_names() == ["case: overset-1", "case: overset-2"]

    def test_an_unchanged_list_does_not_rebuild_the_menu(self, panel):
        panel.set_related_meshes([_mesh("donor")])
        action = panel._related.shape_actions[0]
        panel.set_related_meshes([_mesh("donor")])
        assert panel._related.shape_actions[0] is action
        moved = _mesh("donor")
        moved.vertices[6] = [2.0, 2.0, 2.0]
        panel.set_related_meshes([moved])
        assert panel._related.shapes[0].vertices[6] == [2.0, 2.0, 2.0]

    def test_a_hidden_row_stays_hidden_when_the_mesh_changes(self, panel):
        panel.set_related_meshes([_mesh("donor"), _mesh("other")])
        panel._related.shape_actions[0].setChecked(False)
        moved = _mesh("donor")
        moved.vertices[6] = [2.0, 2.0, 2.0]
        panel.set_related_meshes([moved, _mesh("other")])
        assert [m.label for m in panel._related.visible_shapes()] == ["other"]

    def test_master_switch_and_view_state(self, panel):
        panel.set_related_meshes([_mesh("donor")])
        assert BlockMeshPanel.VIEW_OVERLAYS["related_cases"] == "_related"
        panel._related.master.setChecked(False)
        assert panel._related.visible_shapes() == []
        assert panel.visible_overlay_names() == []

    def test_clear_and_an_empty_list_remove_them(self, panel):
        panel.set_related_meshes([_mesh("donor")])
        panel.set_related_meshes([])
        assert panel._related.shapes == []
        panel.set_related_meshes([_mesh("donor")])
        panel.clear()
        assert panel._related.shapes == [] and panel._related.shape_actions == []

    def test_not_offered_for_stl_export(self, panel):
        panel.set_related_meshes([_mesh("donor")])
        assert panel._exportable_topo_shapes() == []
        assert not panel._export_stl_act.isEnabled()


class _Plotter:
    def __init__(self):
        self.meshes: list[dict] = []
        self.labels: list[str] = []

    def add_mesh(self, mesh, **kw):
        self.meshes.append({"mesh": mesh, **kw})

    def add_point_labels(self, _points, labels, **_kw):
        self.labels += list(labels)

    def __getattr__(self, _name):
        return lambda *a, **k: None


SETTINGS = RenderSettings(
    show_vertices=False, show_labels=False, show_edges=False, show_block_labels=False,
    color_blocks=False, solid_blocks=False, show_boundary=False, show_axes=False,
    show_grid=False, show_bounds=False, label_font_size=10, selected_vertex=None,
)


class TestRenderer:
    def test_outline_overset_faces_and_label(self):
        plotter = _Plotter()
        mesh = _mesh("donor")
        mesh.color = "magenta"
        BlockMeshRenderer(plotter).render(None, SETTINGS, [], related_meshes=[mesh])
        assert [m.get("style") for m in plotter.meshes] == ["wireframe", None]
        assert {m["color"] for m in plotter.meshes} == {"magenta"}
        assert plotter.meshes[1]["mesh"].n_cells == 1  # the one overset face
        assert plotter.labels == ["donor"]

    def test_a_mesh_without_overset_patches_is_an_outline_only(self):
        plotter = _Plotter()
        BlockMeshRenderer(plotter).render(None, SETTINGS, [], related_meshes=[_mesh("m", overset=False)])
        assert [m.get("style") for m in plotter.meshes] == ["wireframe"]

    def test_it_is_not_clipped_to_the_open_cases_mesh(self):
        """A main case drawn over its donor is larger than the donor by design."""
        from foam.block_mesh_extractor import BlockMeshData

        plotter = _Plotter()
        big = _mesh("background", overset=False)
        big.vertices = [[c * 10 - 5 for c in v] for v in big.vertices]
        own = BlockMeshData(vertices=[list(map(float, v)) for v in CUBE], hex_blocks=[list(range(8))])
        BlockMeshRenderer(plotter).render(own, SETTINGS, [], related_meshes=[big])
        outline = next(m["mesh"] for m in plotter.meshes if m.get("style") == "wireframe")
        assert tuple(outline.bounds) == (-5.0, 5.0, -5.0, 5.0, -5.0, 5.0)
        assert plotter.labels == ["background"]  # no "(clipped)" mark


@pytest.fixture
def window(qapp, destroy_widget, temp_config):
    cfg = temp_config
    original = {name: cfg.get_feature(name) for name in ("terminal", "blockmesh")}
    cfg.set_feature("terminal", False)
    cfg.set_feature("blockmesh", True)
    from ui.main_window import MainWindow

    win = MainWindow()
    yield win
    win._file_list_refresh_timer.stop()
    if win._case_dir_watcher.directories():
        win._case_dir_watcher.removePaths(win._case_dir_watcher.directories())
    win._stop_foam_monitor()
    if win.block_mesh_panel is not None:
        win.block_mesh_panel.shutdown()
    try:
        destroy_widget(win)
    finally:
        for name, value in original.items():
            cfg.set_feature(name, value)


def _related(win) -> list[tuple[str, str]]:
    return [(m.label, m.kind) for m in win.block_mesh_panel._related.shapes]


class TestWindow:
    def test_main_case_shows_its_donor_and_the_donor_its_main_case(self, window):
        group = ROOT / "tutorials" / "floatingBody"
        window._load_case_dir(str(group / "background"))
        assert _related(window) == [("floatingBody", "mesh donor")]
        window._load_case_dir(str(group / "floatingBody"))
        assert _related(window) == [("background", "main case")]
        window._close_case()
        assert _related(window) == []

    def test_a_lone_case_shows_none(self, window):
        window._load_case_dir(str(ROOT / "tutorials" / "floatingBody" / "background"))
        window._load_case_dir(str(ROOT / "tutorials" / "damBreak"))
        assert _related(window) == []

    def test_cases_only_run_by_the_folder_script_are_not_drawn(self, window, tmp_path):
        """A tutorial category's Allrun makes a group of independent cases."""
        for name in ("a", "b"):
            (tmp_path / name / "system").mkdir(parents=True)
            (tmp_path / name / "system" / "blockMeshDict").write_text(
                (ROOT / "tutorials/floatingBody/background/system/blockMeshDict").read_text()
            )
        (tmp_path / "Allrun").write_text("(cd a && ./Allrun)\n(cd b && ./Allrun)\n")
        window._load_case_dir(str(tmp_path / "a"))
        assert window._case_group is not None
        assert _related(window) == []

    def test_a_donor_edited_elsewhere_shows_at_the_next_reload(self, window, tmp_path):
        import shutil

        group = tmp_path / "fb"
        shutil.copytree(ROOT / "tutorials" / "floatingBody", group)
        window._load_case_dir(str(group / "background"))
        before = window.block_mesh_panel._related.shapes[0].vertices[6]
        donor = group / "floatingBody" / "system" / "blockMeshDict"
        donor.write_text(donor.read_text().replace("scale   1;", "scale   2;"))
        window._reload_file_list()
        after = window.block_mesh_panel._related.shapes[0].vertices[6]
        assert after == [c * 2 for c in before]
