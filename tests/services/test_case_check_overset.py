# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Check Case's overset rules, on copies of the bundled floatingBody pair.

Each test breaks one thing in a working set-up and expects exactly that
finding; tests/services/test_case_check_corpus.py is the other half, that
nothing is said about a set-up that works.
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from services import case_check as cc

ROOT = Path(__file__).resolve().parents[2]
OVERSET_CODES = {
    cc.OVERSET_NO_INTERPOLATION, cc.OVERSET_NO_ZONE_ID, cc.MERGE_CASE_MISSING,
    cc.OVERSET_NO_OVERLAP, cc.OVERSET_ENCLOSES,
}


@pytest.fixture
def group(tmp_path):
    """floatingBody, with 0/ in place as restore0Dir leaves it."""
    root = tmp_path / "floatingBody"
    shutil.copytree(ROOT / "tutorials" / "floatingBody", root)
    shutil.copytree(root / "background" / "0.orig", root / "background" / "0")
    return root


def _overset(case: Path, **kwargs) -> list[cc.Finding]:
    return [f for f in cc.check_case(str(case), **kwargs).findings if f.code in OVERSET_CODES]


def _edit(path: Path, pattern: str, replacement: str, count: int = 1) -> None:
    text = path.read_text()
    new, n = re.subn(pattern, replacement, text, count=count, flags=re.S)
    assert n, f"{pattern!r} not in {path.name}"
    path.write_text(new)


def _scale_donor(group: Path, factor: str) -> None:
    _edit(group / "floatingBody/system/blockMeshDict", r"scale\s+1;", f"scale {factor};")


class TestWorkingSetUp:
    def test_the_bundled_pair_has_no_overset_finding(self, group):
        assert _overset(group / "background") == []
        assert _overset(group / "floatingBody") == []

    def test_a_mesh_only_case_is_asked_nothing(self, group):
        """aeroFoil_overset: an overset solver's name in controlDict, no fields, never run."""
        donor = group / "floatingBody"
        _edit(donor / "system/controlDict", r"application\s+\w+;", "application overInterDyMFoam;")
        assert not (donor / "system/fvSchemes").read_text().count("oversetInterpolation")
        assert _overset(donor) == []


class TestSolverNeeds:
    def test_no_overset_interpolation_in_fv_schemes(self, group):
        case = group / "background"
        _edit(case / "system/fvSchemes", r"oversetInterpolation\s*\{.*?\}", "")
        (finding,) = _overset(case)
        assert (finding.code, finding.severity, finding.path) == (
            cc.OVERSET_NO_INTERPOLATION, cc.ERROR, "system/fvSchemes",
        )
        assert finding.args == {"solver": "overInterDyMFoam"}

    def test_unsaved_fv_schemes_counts(self, group):
        case = group / "background"
        schemes = case / "system/fvSchemes"
        broken = re.sub(r"oversetInterpolation\s*\{.*?\}", "", schemes.read_text(), flags=re.S)
        found = _overset(case, read_text=lambda p: broken if p == str(schemes) else None)
        assert [f.code for f in found] == [cc.OVERSET_NO_INTERPOLATION]

    def test_an_include_that_cannot_be_followed_keeps_it_quiet(self, group):
        case = group / "background"
        _edit(case / "system/fvSchemes", r"oversetInterpolation\s*\{.*?\}", '#include "elsewhere"')
        assert _overset(case) == []

    def test_no_zone_id_field(self, group):
        case = group / "background"
        (case / "0" / "zoneID").unlink()
        (case / "0.orig" / "zoneID").unlink()
        (finding,) = _overset(case)
        assert (finding.code, finding.severity, finding.path) == (
            cc.OVERSET_NO_ZONE_ID, cc.WARNING, "0",
        )

    @pytest.mark.parametrize("place", ["0.orig", "constant"])
    def test_zone_id_is_found_where_the_solver_looks(self, group, place):
        case = group / "background"
        (case / "0" / "zoneID").unlink()
        if place != "0.orig":
            (case / "0.orig" / "zoneID").rename(case / place / "zoneID")
        assert _overset(case) == []

    def test_another_solver_is_not_an_overset_case(self, group):
        case = group / "background"
        _edit(case / "system/controlDict", r"application\s+\w+;", "application interFoam;")
        _edit(case / "system/fvSchemes", r"oversetInterpolation\s*\{.*?\}", "")
        (case / "0" / "zoneID").unlink()
        (case / "0.orig" / "zoneID").unlink()
        assert _overset(case) == []


class TestMergedCase:
    def test_the_merged_case_is_not_there(self, group):
        (group / "floatingBody").rename(group / "body")
        (finding,) = _overset(group / "background")
        assert (finding.code, finding.severity) == (cc.MERGE_CASE_MISSING, cc.WARNING)
        assert (finding.path, finding.line) == ("Allrun.pre", 10)
        assert finding.args == {"case": "floatingBody"}

    def test_a_folder_the_script_makes_first_is_not_missing(self, group):
        (group / "floatingBody").rename(group / "body")
        script = group / "background" / "Allrun.pre"
        script.write_text(script.read_text().replace(
            "runApplication mergeMeshes", "cp -r ../body ../floatingBody\nrunApplication mergeMeshes"
        ))
        assert _overset(group / "background") == []


class TestBoxes:
    def test_donor_nowhere_near_the_background(self, group):
        """Millimetres without `scale 0.001`: 0.2-0.8 becomes 200-800."""
        _scale_donor(group, "1000")
        (finding,) = _overset(group / "background")
        assert (finding.code, finding.severity, finding.path) == (
            cc.OVERSET_NO_OVERLAP, cc.WARNING, "system/blockMeshDict",
        )
        assert finding.args == {"case": "floatingBody"}

    def test_donor_swallowing_the_background(self, group):
        donor = group / "floatingBody/system/blockMeshDict"
        _edit(donor, r"vertices\s*\(.*?\n\);", "vertices\n(\n"
              "    (-300 -300 -300) (300 -300 -300) (300 300 -300) (-300 300 -300)\n"
              "    (-300 -300 300) (300 -300 300) (300 300 300) (-300 300 300)\n);")
        (finding,) = _overset(group / "background")
        assert finding.code == cc.OVERSET_ENCLOSES
        assert finding.args["case"] == "floatingBody" and int(finding.args["ratio"]) > 100

    def test_a_donor_reaching_outside_is_legal(self, group):
        """overInterDyMFoam/twoSquaresOutDomain: the mesh may leave the domain."""
        _scale_donor(group, "1.9")  # 0.38-1.52: out through the top and two sides
        assert _overset(group / "background") == []

    def test_a_donor_a_little_larger_than_the_background_is_not_reported(self, group):
        donor = group / "floatingBody/system/blockMeshDict"
        _edit(donor, r"vertices\s*\(.*?\n\);", "vertices\n(\n"
              "    (-1 -1 -1) (2 -1 -1) (2 2 -1) (-1 2 -1)\n"
              "    (-1 -1 2) (2 -1 2) (2 2 2) (-1 2 2)\n);")
        assert _overset(group / "background") == []

    def test_a_script_that_moves_a_mesh_makes_the_boxes_uncertain(self, group):
        _scale_donor(group, "1000")
        script = group / "floatingBody" / "Allrun.pre"
        script.write_text(script.read_text() + "runApplication transformPoints -scale 0.001\n")
        assert _overset(group / "background") == []

    def test_unsaved_background_block_mesh_counts(self, group):
        case = group / "background"
        own = case / "system/blockMeshDict"
        moved = re.sub(r"scale\s+1;", "scale 0.1;", own.read_text())  # -0.02-0.12: off the donor
        found = _overset(case, read_text=lambda p: moved if p == str(own) else None)
        assert [f.code for f in found] == [cc.OVERSET_NO_OVERLAP]

    def test_a_donor_without_a_block_mesh_dict_says_nothing(self, group):
        (group / "floatingBody/system/blockMeshDict").unlink()
        assert _overset(group / "background") == []
