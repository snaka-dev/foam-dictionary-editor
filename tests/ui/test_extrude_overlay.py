# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""The extrude ▾ overlay: extrudeMeshDict previews in the 3-D view.

State and plumbing only -- which previews reach the menu and the renderer.
The drawing needs a real X display and is checked by hand.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from foam.parser import OpenFoamParser
from ui.panels import block_mesh_panel
from ui.panels.block_mesh_panel import BlockMeshPanel, _polygons

pytestmark = pytest.mark.skipif(
    not block_mesh_panel._PYVISTA_OK, reason="pyvista/pyvistaqt not installed"
)

BLOCK = """
vertices ( (0 0 0) (1 0 0) (1 1 0) (0 1 0) (0 0 1) (1 0 1) (1 1 1) (0 1 1) );
blocks ( hex (0 1 2 3 4 5 6 7) (1 1 1) simpleGrading (1 1 1) );
boundary ( front { type patch; faces ( (4 5 6 7) ); } );
"""
EXTRUDE = """
constructFrom patch; sourceCase "<case>"; sourcePatches (front); flipNormals false;
extrudeModel linearNormal; nLayers 2; expansionRatio 1;
linearNormalCoeffs { thickness 0.5; }
"""


@pytest.fixture
def panel(qapp, destroy_widget):
    p = BlockMeshPanel()
    yield p
    p.shutdown()
    destroy_widget(p)


def _case(tmp_path: Path, block: str = BLOCK, extrude: str = EXTRUDE) -> str:
    (tmp_path / "system").mkdir()
    (tmp_path / "system" / "blockMeshDict").write_text(block)
    path = tmp_path / "system" / "extrudeMeshDict"
    path.write_text(extrude)
    return str(path)


def _update(panel: BlockMeshPanel, path: str, text: str | None = None) -> None:
    root = OpenFoamParser(text if text is not None else Path(path).read_text()).parse()
    panel.update_extrude(path, root, fork="foundation", version=12)


def test_a_row_per_dictionary(panel, tmp_path):
    path = _case(tmp_path)
    _update(panel, path)
    assert [a.text() for a in panel._extrude.shape_actions] == ["linearNormal 0.5 (front)"]
    assert panel.visible_overlay_names() == ["extrudeMesh: linearNormal 0.5 (front)"]
    assert BlockMeshPanel.VIEW_OVERLAYS["extrude_mesh"] == "_extrude"
    assert panel._extrude.shapes[0].source_file == "extrudeMeshDict"


def test_not_drawn_is_listed_with_why(panel, tmp_path):
    path = _case(tmp_path, extrude=EXTRUDE.replace("(front)", "(nowhere)"))
    _update(panel, path)
    assert panel._extrude.shapes == []
    assert len(panel._extrude.non_geometric) == 1


def test_refresh_follows_the_block_mesh(panel, tmp_path):
    path = _case(tmp_path)
    _update(panel, path)
    assert max(p[2] for p in panel._extrude.shapes[0].points) == 1.5
    (tmp_path / "system" / "blockMeshDict").write_text(
        BLOCK.replace("(0 0 1) (1 0 1) (1 1 1) (0 1 1)", "(0 0 2) (1 0 2) (1 1 2) (0 1 2)"))
    panel.refresh_extrude()
    assert max(p[2] for p in panel._extrude.shapes[0].points) == 2.5


def test_forget_and_clear(panel, tmp_path):
    path = _case(tmp_path)
    _update(panel, path)
    panel.forget_file(path)
    assert panel._extrude.shapes == [] and panel._extrude_inputs == {}
    _update(panel, path)
    panel.clear()
    assert panel._extrude.shapes == [] and panel._extrude_inputs == {}


def test_never_offered_for_stl_export(panel, tmp_path):
    _update(panel, _case(tmp_path))
    assert not panel._export_stl_act.isEnabled()


def test_render_passes_the_previews(panel, tmp_path, monkeypatch):
    seen = {}

    class _Renderer:
        def render(self, *args):
            seen["extrude"] = args[-1]

    monkeypatch.setattr(panel, "_renderer", _Renderer())
    _update(panel, _case(tmp_path))
    panel._render()
    assert [s.label for s in seen["extrude"]] == ["linearNormal 0.5 (front)"]
    panel._extrude.master.setChecked(False)
    panel._render()
    assert seen["extrude"] == []


def test_surface_read_once(panel, tmp_path, monkeypatch):
    import numpy as np

    class _Mesh:
        points = np.array([[0.0, 0, 0], [1, 0, 0], [0, 1, 0]])
        faces = np.array([3, 0, 1, 2])

    reads = []
    monkeypatch.setattr(block_mesh_panel, "read_surface_mesh",
                        lambda p: reads.append(p) or _Mesh())
    (tmp_path / "constant").mkdir()
    (tmp_path / "constant" / "s.vtk").write_text("")
    path = _case(tmp_path, extrude=EXTRUDE.replace(
        "constructFrom patch;", 'constructFrom surface; surface "<constant>/s.vtk";'))
    _update(panel, path)
    panel.refresh_extrude()
    assert len(reads) == 1
    assert panel._extrude.shapes[0].label == "linearNormal 0.5 (s.vtk)"


def test_polygons():
    assert _polygons([3, 0, 1, 2, 4, 2, 3, 4, 5]) == [[0, 1, 2], [2, 3, 4, 5]]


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


def _settings():
    from ui.panels.block_mesh_renderer import RenderSettings

    return RenderSettings(
        show_vertices=False, show_labels=False, show_edges=False, show_block_labels=False,
        color_blocks=False, solid_blocks=False, show_boundary=False, show_axes=False,
        show_grid=False, show_bounds=False, label_font_size=10, selected_vertex=None,
    )


def _shape(tmp_path: Path, extrude: str = EXTRUDE):
    from foam import extrude_preview as ep

    path = _case(tmp_path, extrude=extrude)
    root = OpenFoamParser(Path(path).read_text()).parse()
    plan = ep.plan_extrusion(root, tmp_path, fork="foundation", version=12)
    return ep.build_shape(plan, ep.extrude_label(plan))


class TestRenderer:
    def test_outline_source_faces_arrow_and_label(self, tmp_path):
        from ui.panels.block_mesh_renderer import (
            _EXTRUDE_COLOR,
            _EXTRUDE_GLYPH_COLOR,
            BlockMeshRenderer,
        )

        plotter = _Plotter()
        BlockMeshRenderer(plotter).render(None, _settings(), [], extrude_shapes=[_shape(tmp_path)])
        colours = [m["color"] for m in plotter.meshes]
        assert colours == [_EXTRUDE_COLOR] * 3 + [_EXTRUDE_GLYPH_COLOR]
        swept = plotter.meshes[0]["mesh"]
        assert swept.n_cells == 6 and tuple(swept.bounds) == (0.0, 1.0, 0.0, 1.0, 1.0, 1.5)
        assert plotter.meshes[2]["mesh"].n_cells == 1  # the source face
        assert plotter.labels == ["linearNormal 0.5 (front)"]

    def test_wedge_axis_and_arc(self, tmp_path):
        from ui.panels.block_mesh_renderer import _EXTRUDE_GLYPH_COLOR, BlockMeshRenderer

        text = EXTRUDE.replace("linearNormal;", "wedge;").replace(
            "linearNormalCoeffs { thickness 0.5; }",
            "sectorCoeffs { axisPt (0 0 0); axis (0 1 0); angle 5; }")
        plotter = _Plotter()
        BlockMeshRenderer(plotter).render(None, _settings(), [], extrude_shapes=[_shape(tmp_path, text)])
        glyphs = [m for m in plotter.meshes if m["color"] == _EXTRUDE_GLYPH_COLOR]
        assert len(glyphs) == 2  # the axis and the arc
        assert plotter.labels == ["wedge 5 deg (front)"]
