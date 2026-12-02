# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
from __future__ import annotations

import os
from pathlib import Path

import pytest

from services.case_group import (
    MAX_SIBLINGS,
    ROLE_DONOR,
    ROLE_MAIN,
    ROLE_MEMBER,
    find_case_group,
)

V2606 = Path("/usr/lib/openfoam/openfoam2606/tutorials")


def _case(parent: Path, name: str, **scripts: str) -> Path:
    case = parent / name
    (case / "system").mkdir(parents=True)
    for script, text in scripts.items():
        (case / script.replace("_", ".")).write_text(text)
    return case


def _roles(group) -> list[tuple[str, str]]:
    return [(m.name, m.role) for m in group.members]


MERGE = 'cd "${0%/*}" || exit\nrunApplication blockMesh\nrunApplication mergeMeshes . ../donor -overwrite\n'


class TestMergeMeshes:
    def test_main_case_finds_its_donor(self, tmp_path):
        main = _case(tmp_path, "background", Allrun_pre=MERGE)
        _case(tmp_path, "donor")
        group = find_case_group(str(main))
        assert _roles(group) == [("background", ROLE_MAIN), ("donor", ROLE_DONOR)]
        assert group.root == str(tmp_path)
        assert group.scripts == ()

    def test_donor_finds_the_case_that_merges_it(self, tmp_path):
        _case(tmp_path, "background", Allrun_pre=MERGE)
        donor = _case(tmp_path, "donor")
        group = find_case_group(str(donor))
        assert _roles(group) == [("background", ROLE_MAIN), ("donor", ROLE_DONOR)]
        assert group.role_of(str(donor)) == ROLE_DONOR
        assert [m.name for m in group.others(str(donor))] == ["background"]

    def test_two_donors_keep_script_order(self, tmp_path):
        main = _case(
            tmp_path, "background",
            Allrun="runApplication -s 1 \\\n    mergeMeshes . ../overset-2 -overwrite\n"
                   "runApplication -s 2 mergeMeshes  . ../overset-1 -overwrite\n",
        )
        _case(tmp_path, "overset-1")
        _case(tmp_path, "overset-2")
        assert [m.name for m in find_case_group(str(main)).members] == [
            "background", "overset-2", "overset-1",
        ]

    def test_option_values_are_not_cases(self, tmp_path):
        main = _case(
            tmp_path, "background",
            Allrun="mergeMeshes -addRegion air -overwrite . ../donor\n",
        )
        _case(tmp_path, "donor")
        _case(tmp_path, "air")
        assert [m.name for m in find_case_group(str(main)).members] == ["background", "donor"]

    def test_donor_outside_the_folder_has_no_common_root(self, tmp_path):
        main = _case(tmp_path / "study", "background", Allrun="mergeMeshes . ../../meshes/rotor\n")
        _case(tmp_path / "meshes", "rotor")
        group = find_case_group(str(main))
        assert _roles(group) == [("background", ROLE_MAIN), ("rotor", ROLE_DONOR)]
        assert group.root is None

    @pytest.mark.parametrize("line", [
        "mergeMeshes . $DONOR -overwrite",          # a variable is not guessed at
        "mergeMeshes . ../missing -overwrite",      # no such folder
        "# mergeMeshes . ../donor -overwrite",      # commented out
        "mergeMeshes . . -overwrite",               # itself
        "mergeMeshes -help",
    ])
    def test_lines_that_say_nothing(self, tmp_path, line):
        main = _case(tmp_path, "background", Allrun=line + "\n")
        _case(tmp_path, "donor")
        assert find_case_group(str(main)) is None

    def test_merge_after_cd_is_read_where_it_runs(self, tmp_path):
        """`( cd bg && mergeMeshes . ../donor )` in a case's script is about bg."""
        other = _case(tmp_path, "other", Allrun="( cd ../background && mergeMeshes . ../donor )\n")
        _case(tmp_path, "background")
        _case(tmp_path, "donor")
        assert find_case_group(str(other)) is None
        group = find_case_group(str(tmp_path / "background"))
        assert _roles(group) == [("background", ROLE_MAIN), ("donor", ROLE_DONOR)]

    def test_unsaved_script_text_counts(self, tmp_path):
        main = _case(tmp_path, "background", Allrun="runApplication blockMesh\n")
        _case(tmp_path, "donor")
        script = os.path.join(os.path.realpath(main), "Allrun")
        assert find_case_group(str(main)) is None
        group = find_case_group(str(main), lambda p: MERGE if p == script else None)
        assert [m.name for m in group.members] == ["background", "donor"]

    def test_lone_case(self, tmp_path):
        assert find_case_group(str(_case(tmp_path, "cavity", Allrun="runApplication blockMesh\n"))) is None
        assert find_case_group(str(tmp_path / "nowhere")) is None

    def test_a_crowded_folder_is_not_searched(self, tmp_path):
        """The donor of a main case in a run directory is still found from the
        main case, but nothing is read to find who merges a given case."""
        main = _case(tmp_path, "background", Allrun_pre=MERGE)
        donor = _case(tmp_path, "donor")
        for i in range(MAX_SIBLINGS):
            (tmp_path / f"case{i}").mkdir()
        assert find_case_group(str(main)) is not None
        assert find_case_group(str(donor)) is None


class TestFolderScript:
    def test_cases_the_folder_script_runs_are_members(self, tmp_path):
        (tmp_path / "Allrun").write_text(
            "(cd precursor && ./Allrun)\n(cd main && ./Allrun)\n( cd notACase && ls )\n"
        )
        _case(tmp_path, "precursor")
        main = _case(tmp_path, "main")
        _case(tmp_path, "bystander")
        (tmp_path / "notACase").mkdir()
        group = find_case_group(str(main))
        assert _roles(group) == [("precursor", ROLE_MEMBER), ("main", ROLE_MEMBER)]
        assert group.scripts == ("Allrun",)

    def test_a_case_the_script_does_not_name_stands_alone(self, tmp_path):
        (tmp_path / "Allrun").write_text("(cd a && ./Allrun)\n(cd b && ./Allrun)\n")
        _case(tmp_path, "a")
        _case(tmp_path, "b")
        assert find_case_group(str(_case(tmp_path, "bystander"))) is None

    def test_script_members_join_a_merge_group(self, tmp_path):
        (tmp_path / "Allrun.pre").write_text(
            "( cd shape && ./Allrun.pre )\n( cd donor && ./Allrun.pre )\n"
            "( cd background && ./Allrun.pre )\n"
        )
        _case(tmp_path, "shape")
        _case(tmp_path, "donor")
        main = _case(tmp_path, "background", Allrun_pre=MERGE)
        group = find_case_group(str(main))
        assert _roles(group) == [
            ("background", ROLE_MAIN), ("donor", ROLE_DONOR), ("shape", ROLE_MEMBER),
        ]
        assert group.scripts == ("Allrun.pre",)

    def test_plain_cd_lines(self, tmp_path):
        (tmp_path / "Allrun").write_text("cd a\n./Allrun\ncd ../b\n./Allrun\n")
        a = _case(tmp_path, "a")
        _case(tmp_path, "b")
        assert [m.name for m in find_case_group(str(a)).members] == ["a", "b"]

    def test_loop_variable_names_nothing(self, tmp_path):
        (tmp_path / "Allrun").write_text("for c in a b\ndo\n    ( cd $c && ./Allrun )\ndone\n")
        a = _case(tmp_path, "a")
        _case(tmp_path, "b")
        assert find_case_group(str(a)) is None


@pytest.mark.skipif(not V2606.is_dir(), reason="needs the OpenFOAM v2606 tutorials")
class TestV2606Tutorials:
    @pytest.mark.parametrize("case, expected", [
        ("multiphase/overInterDyMFoam/floatingBody/floatingBody",
         [("background", "main"), ("floatingBody", "donor")]),
        ("multiphase/overInterDyMFoam/rigidBodyHull/overset-2",
         [("background", "main"), ("overset-1", "donor"), ("overset-2", "donor")]),
        ("incompressible/overPimpleDyMFoam/cylinder/cylinderAndBackground",
         [("cylinderAndBackground", "main"), ("cylinderMesh", "donor")]),
        ("incompressible/overSimpleFoam/aeroFoil/aeroFoil_snappyHexMesh",
         [("background_overset", "main"), ("aeroFoil_overset", "donor"),
          ("aeroFoil_snappyHexMesh", "member"), ("background_snappyHexMesh", "member")]),
    ])
    def test_overset_groups(self, case, expected):
        assert _roles(find_case_group(str(V2606 / case))) == expected

    @pytest.mark.parametrize("case", [
        "incompressible/overPimpleDyMFoam/twoSimpleRotors",  # overset in one case
        "incompressible/icoFoam/cavity/cavity",              # folder script loops over a variable
        "multiphase/interFoam/laminar/damBreak/damBreak",
    ])
    def test_single_cases(self, case):
        assert find_case_group(str(V2606 / case)) is None
