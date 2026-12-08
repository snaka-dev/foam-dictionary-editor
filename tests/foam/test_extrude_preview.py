# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""foam/extrude_preview.py: what an extrudeMeshDict builds, for the 3-D view.

The tutorial expectations at the bottom were checked against the meshes the
real extrudeMesh built (2026-12-05): v2606 climbingRod and cylinderMesh
(constructFrom surface) and Foundation 14 wallBoiling gave the same bounding
box as the swept outline; v2606 waterChannel and Foundation 14 wave the same
for the swept part beside the source mesh (constructFrom mesh).
"""
from __future__ import annotations

import math
from pathlib import Path

import pytest

from foam import extrude_preview as ep
from foam.parser import OpenFoamParser

F, OC = "foundation", "opencfd"

# A unit cube; patch "front" is z = 1, "back" z = 0, written inward on purpose
# so the outward orientation is the code's doing.
BLOCK_MESH = """
vertices ( (0 0 0) (1 0 0) (1 1 0) (0 1 0) (0 0 1) (1 0 1) (1 1 1) (0 1 1) );
blocks ( hex (0 1 2 3 4 5 6 7) (1 1 1) simpleGrading (1 1 1) );
boundary
(
    front { type patch; faces ( (4 7 6 5) ); }
    back  { type patch; faces ( (0 1 2 3) ); }
    sides { type wall; faces ( (0 4 5 1) ); }
);
"""


def case(tmp_path: Path, extrude: str, block: str = BLOCK_MESH, name: str = "case") -> Path:
    c = tmp_path / name
    (c / "system").mkdir(parents=True)
    (c / "system" / "blockMeshDict").write_text(block)
    (c / "system" / "extrudeMeshDict").write_text(extrude)
    return c


def shape(c: Path, fork: str | None = F, version: float | None = 12) -> ep.ExtrudeShape:
    root = OpenFoamParser((c / "system" / "extrudeMeshDict").read_text()).parse()
    plan = ep.plan_extrusion(root, c, fork=fork, version=version)
    assert plan is not None
    return ep.build_shape(plan, ep.extrude_label(plan))


def bounds(s: ep.ExtrudeShape) -> tuple[list[float], list[float]]:
    lo = [round(min(p[i] for p in s.points), 9) for i in range(3)]
    hi = [round(max(p[i] for p in s.points), 9) for i in range(3)]
    return lo, hi


LINEAR = """
constructFrom patch; sourceCase "<case>"; sourcePatches (front); flipNormals false;
extrudeModel linearNormal; nLayers 3; expansionRatio 1;
linearNormalCoeffs { thickness 0.5; }
"""


class TestLinear:
    def test_outward_from_the_block(self, tmp_path):
        s = shape(case(tmp_path, LINEAR))
        assert bounds(s) == ([0, 0, 1], [1, 1, 1.5])
        assert len(s.source_faces) == 1 and len(s.faces) == 1 + 1 + 4
        assert s.arrow == ((0.5, 0.5, 1.0), (0.5, 0.5, 1.5))
        assert s.label == "linearNormal 0.5 (front)"

    def test_flip_normals(self, tmp_path):
        s = shape(case(tmp_path, LINEAR.replace("flipNormals false", "flipNormals true")))
        assert bounds(s) == ([0, 0, 0.5], [1, 1, 1])

    def test_back_patch_goes_the_other_way(self, tmp_path):
        s = shape(case(tmp_path, LINEAR.replace("(front)", "(back)")))
        assert bounds(s) == ([0, 0, -0.5], [1, 1, 0])

    def test_direction(self, tmp_path):
        text = LINEAR.replace("linearNormal;", "linearDirection;").replace(
            "linearNormalCoeffs { thickness 0.5; }",
            "linearDirectionCoeffs { direction (0 2 0); thickness 3; }")
        s = shape(case(tmp_path, text))
        assert bounds(s) == ([0, 0, 1], [1, 4, 1])

    def test_regex_source_patches(self, tmp_path):
        s = shape(case(tmp_path, LINEAR.replace("(front)", '("f.*")')))
        assert len(s.source_faces) == 1

    def test_missing_patch(self, tmp_path):
        s = shape(case(tmp_path, LINEAR.replace("(front)", "(nowhere)")))
        assert s.faces == [] and s.reason == ep.NO_PATCH and not s.drawable


WEDGE = """
constructFrom patch; sourceCase "$FOAM_CASE"; sourcePatches (sides); flipNormals false;
extrudeModel wedge;
sectorCoeffs { axisPt (0 0 0); axis (0 0 1); angle 10; }
"""


class TestSector:
    def test_wedge_is_symmetric_about_the_patch(self, tmp_path):
        s = shape(case(tmp_path, WEDGE))
        half = math.radians(5)
        corner = (1.0, 0.0, 0.0)          # on the sides patch, y = 0
        expected = [(math.cos(a), math.sin(a), 0.0) for a in (-half, half)]
        for e in expected:
            assert any(math.dist(p, e) < 1e-9 for p in s.points), e
        # The source faces sit at -angle/2: extrudeMesh moves the patch there first.
        source = {s.points[i] for f in s.source_faces for i in f}
        assert corner not in source
        assert any(math.dist(p, expected[0]) < 1e-9 for p in source)
        # 10 degrees in 5-degree steps: two rings of side quads.
        assert len(s.faces) == 1 + 1 + 4 * 2
        lo, hi = s.axis
        assert lo[:2] == (0.0, 0.0) and hi[:2] == (0.0, 0.0) and lo[2] < 0 < 1 < hi[2]
        assert len(s.arc) >= 3
        assert s.label == "wedge 10 deg (sides)"

    def test_sector_with_layers_starts_at_the_patch(self, tmp_path):
        text = WEDGE.replace("wedge;", "sector; nLayers 4; expansionRatio 1;")
        s = shape(case(tmp_path, text))
        assert (1.0, 0.0, 0.0) in s.points  # the source corner, unmoved
        assert any(math.dist(p, (math.cos(math.radians(10)), math.sin(math.radians(10)), 0)) < 1e-9
                   for p in s.points)

    def test_opencfd_point(self, tmp_path):
        s = shape(case(tmp_path, WEDGE.replace("axisPt", "point")), OC, 2606)
        assert s.faces and s.reason == ""

    def test_axis_without_a_patch(self, tmp_path):
        s = shape(case(tmp_path, WEDGE.replace("(sides)", "(nowhere)")))
        assert s.faces == [] and s.axis is not None and s.drawable


class TestSource:
    def test_sibling_case(self, tmp_path):
        case(tmp_path, "", name="cavity")
        c = case(tmp_path, LINEAR.replace('"<case>"', '"../cavity"'), block="", name="ext")
        assert bounds(shape(c)) == ([0, 0, 1], [1, 1, 1.5])

    def test_variable_path_is_not_guessed(self, tmp_path):
        s = shape(case(tmp_path, LINEAR.replace('"<case>"', '"$HOME/x"')))
        assert s.reason == ep.NO_SOURCE and not s.drawable

    def test_snappy_source(self, tmp_path):
        c = case(tmp_path, LINEAR)
        (c / "system" / "snappyHexMeshDict").write_text("")
        assert shape(c).reason == ep.SNAPPY_SOURCE

    def test_mesh_moved_before_extrusion(self, tmp_path):
        c = case(tmp_path, LINEAR)
        (c / "Allrun").write_text(
            "runApplication blockMesh\nrunApplication transformPoints -scale '(1 0 1)'\n"
            "runApplication extrudeMesh\n")
        assert shape(c).reason == ep.MESH_MOVED
        (c / "Allrun").write_text(
            "runApplication blockMesh\nrunApplication extrudeMesh\n"
            "runApplication transformPoints -scale '(0.001 0.001 0.001)'\n")
        assert shape(c).reason == ""

    def test_unsaved_block_mesh(self, tmp_path):
        c = case(tmp_path, LINEAR)
        moved = BLOCK_MESH.replace("(0 0 1) (1 0 1) (1 1 1) (0 1 1)", "(0 0 2) (1 0 2) (1 1 2) (0 1 2)")
        root = OpenFoamParser(LINEAR).parse()
        plan = ep.plan_extrusion(root, c, fork=F, version=12,
                                 read_text=lambda p: moved if p.endswith("blockMeshDict") else None)
        assert plan is not None
        assert bounds(ep.build_shape(plan, "")) == ([0, 0, 2], [1, 1, 2.5])

    def test_surface(self, tmp_path):
        c = case(tmp_path, LINEAR.replace("constructFrom patch;",
                                          'constructFrom surface; surface "<constant>/s.vtk";'))
        root = OpenFoamParser((c / "system" / "extrudeMeshDict").read_text()).parse()
        plan = ep.plan_extrusion(root, c, fork=F, version=12)
        assert plan is not None and plan.reason == ep.NO_SOURCE  # no file yet
        (c / "constant").mkdir()
        (c / "constant" / "s.vtk.gz").write_bytes(b"")
        plan = ep.plan_extrusion(root, c, fork=F, version=12)
        assert plan is not None and plan.surface_file == str(c / "constant" / "s.vtk.gz")
        assert ep.extrude_label(plan) == "linearNormal 0.5 (s.vtk)"
        plan.patch = ep.surface_patch([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [[0, 1, 2]], plan.flip)
        assert bounds(ep.build_shape(plan, "")) == ([0, 0, 0], [1, 1, 0.5])


class TestModels:
    def test_not_drawn(self, tmp_path):
        s = shape(case(tmp_path, "extrudeModel polyline;"), OC, 2606)
        assert s.reason == ep.MODEL_NOT_DRAWN and not s.drawable

    def test_settings_unread(self, tmp_path):
        s = shape(case(tmp_path, LINEAR.replace("thickness 0.5;", "thickness $t;")))
        assert s.reason == ep.SETTINGS_UNREAD

    def test_layout_guessed_without_an_installation(self, tmp_path):
        f14 = LINEAR.replace("nLayers 3; expansionRatio 1;", "").replace(
            "thickness 0.5;", "thickness 0.5; nLayers 3; expansionRatio 1;")
        assert bounds(shape(case(tmp_path, f14), None, None)) == ([0, 0, 1], [1, 1, 1.5])

    def test_linear_radial(self, tmp_path):
        text = LINEAR.replace("linearNormal;", "linearRadial;").replace(
            "linearNormalCoeffs { thickness 0.5; }", "linearRadialCoeffs { R 2; }")
        s = shape(case(tmp_path, text))
        assert max(math.dist(p, (0, 0, 0)) for p in s.points) == pytest.approx(2)


def test_signature_follows_values():
    a = OpenFoamParser(LINEAR).parse()
    b = OpenFoamParser(LINEAR.replace("0.5", "0.6")).parse()
    assert repr(ep.signature(a)) != repr(ep.signature(b))
    assert repr(ep.signature(a)) == repr(ep.signature(OpenFoamParser(LINEAR).parse()))


# ── tutorials, against real extrudeMesh runs ────────────────────────────────

TUTORIALS = [
    # (tree, case, fork, version, (lo, hi)) -- bounds from the real mesh
    ("/usr/lib/openfoam/openfoam2606", "multiphase/compressibleInterFoam/laminar/climbingRod",
     OC, 2606, ([0.00635, 0.0, -0.00133], [0.15224, 0.11, 0.00133])),
    ("/opt/openfoam14", "multiRegion/CHT/wallBoiling",
     F, 14, ([0.0, 0.0, -9e-05], [3.5, 0.0106, 9e-05])),
    ("/opt/openfoam14", "incompressibleVoF/wave",
     F, 14, ([1200.0, -300.0, -10.0], [2700.0, 300.0, 10.0])),
]


@pytest.mark.parametrize("tree, rel, fork, version, expected", TUTORIALS)
def test_tutorial_matches_real_extrusion(tree, rel, fork, version, expected):
    c = Path(tree) / "tutorials" / rel
    if not c.is_dir():
        pytest.skip(f"{c} is not installed")
    s = shape(c, fork, version)
    lo, hi = bounds(s)
    assert [round(v, 5) for v in lo] == pytest.approx(expected[0], abs=1e-5)
    assert [round(v, 5) for v in hi] == pytest.approx(expected[1], abs=1e-5)


def test_no_arrow_when_the_normals_disagree():
    # A closed ring of faces facing outwards: no single direction to show.
    pts = [(math.cos(a), math.sin(a), z) for a in (0, 2 * math.pi / 3, 4 * math.pi / 3) for z in (0, 1)]
    faces = [[2 * i, 2 * ((i + 1) % 3), 2 * ((i + 1) % 3) + 1, 2 * i + 1] for i in range(3)]
    plan = ep.ExtrudePlan("linearNormal", "surface", [], False,
                          params=ep.Params(thickness=1.0), patch=ep.Patch(pts, faces))
    s = ep.build_shape(plan, "")
    assert s.faces and s.arrow is None


def test_release_that_cannot_read_it(tmp_path):
    text = LINEAR.replace("extrudeModel linearNormal;", "extrudeModel { type linearNormal; thickness 0.5; }")
    text = text.replace("linearNormalCoeffs { thickness 0.5; }", "")
    assert shape(case(tmp_path, text), OC, 2606).reason == ep.RELEASE_UNREAD
    assert shape(case(tmp_path / "f14", text), F, 14).reason == ""
