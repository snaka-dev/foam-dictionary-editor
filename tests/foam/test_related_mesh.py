# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
from __future__ import annotations

from pathlib import Path

from foam.parser import OpenFoamParser
from foam.related_mesh import MAX_BYTES, read_related_mesh, related_mesh

ROOT = Path(__file__).resolve().parents[2]

HEADER = "FoamFile { version 2.0; format ascii; class dictionary; object blockMeshDict; }\n"
VERTICES = "vertices ( (0 0 0) (1 0 0) (1 1 0) (0 1 0) (0 0 1) (1 0 1) (1 1 1) (0 1 1) );\n"
BLOCK = "blocks ( hex (0 1 2 3 4 5 6 7) (4 4 4) simpleGrading (1 1 1) );\n"
BOUNDARY = """boundary
(
    sides { type overset; faces ( (0 4 7 3) (1 2 6 5) ); }
    floor { type wall; faces ( (0 3 2 1) ); }
);
"""


def _mesh(text: str):
    return related_mesh(OpenFoamParser(HEADER + text).parse(), "donor", "mesh donor", "p")


def _case(tmp_path: Path, text: str) -> Path:
    case = tmp_path / "donor"
    (case / "system").mkdir(parents=True)
    (case / "system" / "blockMeshDict").write_text(HEADER + text, encoding="utf-8")
    return case


class TestRelatedMesh:
    def test_blocks_and_the_overset_faces_only(self):
        mesh = _mesh("scale 2;\n" + VERTICES + BLOCK + BOUNDARY)
        assert (mesh.label, mesh.kind, mesh.path) == ("donor", "mesh donor", "p")
        assert mesh.hex_blocks == [[0, 1, 2, 3, 4, 5, 6, 7]]
        assert mesh.vertices[6] == [2.0, 2.0, 2.0]  # scaled, as the viewer draws it
        assert mesh.overset_faces == [[0, 4, 7, 3], [1, 2, 6, 5]]

    def test_no_overset_patch_is_still_a_mesh(self):
        assert _mesh(VERTICES + BLOCK).overset_faces == []

    def test_a_block_naming_a_missing_vertex_is_left_out(self):
        text = VERTICES + "blocks ( hex (0 1 2 3 4 5 6 7) (1 1 1) simpleGrading (1 1 1)\n"
        text += "         hex (0 1 2 3 4 5 6 99) (1 1 1) simpleGrading (1 1 1) );\n"
        assert _mesh(text).hex_blocks == [[0, 1, 2, 3, 4, 5, 6, 7]]

    def test_nothing_to_draw(self):
        assert _mesh(VERTICES) is None
        assert _mesh("blocks ();\n") is None

    def test_the_menu_never_prints_its_path(self):
        """The overlay menu appends source_file once two rows' differ."""
        assert _mesh(VERTICES + BLOCK).source_file == ""


class TestReadRelatedMesh:
    def test_reads_the_cases_block_mesh_dict(self, tmp_path):
        case = _case(tmp_path, VERTICES + BLOCK + BOUNDARY)
        mesh = read_related_mesh(case, "donor", "mesh donor")
        assert mesh.path == str(case / "system" / "blockMeshDict")
        assert len(mesh.overset_faces) == 2

    def test_variables_and_includes_are_resolved(self, tmp_path):
        case = _case(
            tmp_path,
            '#include "sizes"\nvertices ( (0 0 0) ($L 0 0) ($L $L 0) (0 $L 0)'
            " (0 0 $L) ($L 0 $L) ($L $L $L) (0 $L $L) );\n" + BLOCK,
        )
        (case / "system" / "sizes").write_text("L 3;\n", encoding="utf-8")
        assert read_related_mesh(case, "donor", "k").vertices[6] == [3.0, 3.0, 3.0]

    def test_a_case_without_one_draws_nothing(self, tmp_path):
        (tmp_path / "donor" / "system").mkdir(parents=True)
        assert read_related_mesh(tmp_path / "donor", "donor", "k") is None
        assert read_related_mesh(tmp_path / "nowhere", "x", "k") is None

    def test_an_unreadable_dictionary_draws_nothing(self, tmp_path):
        assert read_related_mesh(_case(tmp_path, "vertices ( (0 0 0"), "donor", "k") is None

    def test_a_huge_file_is_not_parsed(self, tmp_path):
        case = _case(tmp_path, VERTICES + BLOCK + "// " + "x" * MAX_BYTES + "\n")
        assert read_related_mesh(case, "donor", "k") is None

    def test_the_bundled_overset_pair(self):
        donor = read_related_mesh(ROOT / "tutorials/floatingBody/floatingBody", "floatingBody", "k")
        main = read_related_mesh(ROOT / "tutorials/floatingBody/background", "background", "k")
        assert donor.vertices[0] == [0.2, 0.2, 0.1] and donor.vertices[6] == [0.8, 0.8, 0.8]
        assert len(donor.overset_faces) == 6  # the whole block, before subsetMesh cuts the body
        assert main.vertices[0] == [-0.2, -0.2, -0.2] and main.overset_faces == []
