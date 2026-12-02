# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""A folder's Allrun as the steps it runs in each of its cases (services/allrun)."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from services import allrun as ar

ROOT = Path(__file__).resolve().parents[2]
V2606 = Path("/usr/lib/openfoam/openfoam2606/tutorials")
HEAD = '#!/bin/sh\ncd "${0%/*}" || exit\n. ${WM_PROJECT_DIR:?}/bin/tools/RunFunctions\n'


def _case(parent: Path, name: str, application: str = "icoFoam", **scripts: str) -> Path:
    case = parent / name
    (case / "system").mkdir(parents=True)
    (case / "system" / "controlDict").write_text(f"application {application};\n")
    for script, text in scripts.items():
        (case / script.replace("_", ".")).write_text(HEAD + text)
    return case


def _rows(plan: ar.GroupPlan) -> list[tuple[str, str]]:
    return [(row.case, row.step.app or row.step.text) for row in plan.rows]


def _done(case: Path, *apps: str, when: float | None = None) -> None:
    for app in apps:
        path = case / f"log.{app}"
        path.write_text("Starting\nEnd\n")
        if when is not None:
            os.utime(path, (when, when))


@pytest.fixture
def group(tmp_path):
    """The bundled floatingBody pair, in a folder of its own."""
    root = tmp_path / "floatingBody"
    shutil.copytree(ROOT / "tutorials" / "floatingBody", root)
    return root


class TestReading:
    def test_the_bundled_pair_in_the_folder_scripts_order(self, group):
        plan = ar.read_group_allrun(str(group))
        assert plan.script == "Allrun" and plan.root == str(group)
        assert _rows(plan) == [
            ("floatingBody", "blockMesh"), ("floatingBody", "topoSet"),
            ("floatingBody", "subsetMesh"),
            ("background", "blockMesh"), ("background", "mergeMeshes"),
            ("background", "topoSet"), ("background", "restore0Dir"),
            ("background", "setFields"), ("background", "overInterDyMFoam"),
        ]
        assert [os.path.basename(c) for c in plan.cases] == ["floatingBody", "background"]
        # A step read from a case's own script keeps that script and its log;
        # one the folder's script runs after `cd` is a step of that case too.
        merge, solver = plan.rows[4].step, plan.rows[-1].step
        assert (merge.script, merge.log) == ("Allrun.pre", "log.mergeMeshes")
        assert (solver.script, solver.log, solver.kind) == ("Allrun", "log.overInterDyMFoam", ar.RUN)

    def test_plain_cd_lines_and_a_multi_line_subshell(self, tmp_path):
        _case(tmp_path, "a", Allrun="runApplication blockMesh\n")
        _case(tmp_path, "b", Allrun="runApplication blockMesh\nrunApplication $(getApplication)\n")
        (tmp_path / "Allrun").write_text(HEAD + "cd a\n./Allrun\ncd ..\n(\n    cd b\n    ./Allrun\n)\n")
        assert _rows(ar.read_group_allrun(str(tmp_path))) == [
            ("a", "blockMesh"), ("b", "blockMesh"), ("b", "icoFoam"),
        ]

    def test_a_loop_over_a_variable_is_not_followed(self, tmp_path):
        _case(tmp_path, "a", Allrun="runApplication blockMesh\n")
        _case(tmp_path, "b", Allrun="runApplication blockMesh\n")
        (tmp_path / "Allrun").write_text(
            HEAD + "(cd a && ./Allrun)\nfor c in b\ndo\n    ( cd $c && ./Allrun )\ndone\n"
        )
        plan = ar.read_group_allrun(str(tmp_path))
        assert _rows(plan) == [("a", "blockMesh")]
        assert {ar.NOTE_SUBDIRECTORY, ar.NOTE_BRANCHES} <= plan.notes

    def test_other_commands_in_a_case_are_rows_without_a_log(self, tmp_path):
        _case(tmp_path, "a")
        (tmp_path / "Allrun").write_text(HEAD + "(cd a && foamCleanTutorials && runApplication blockMesh)\n")
        plan = ar.read_group_allrun(str(tmp_path))
        assert [(r.case, r.step.kind) for r in plan.rows] == [("a", ar.OTHER), ("a", ar.RUN)]

    def test_no_script_or_no_case_reached(self, tmp_path):
        assert ar.read_group_allrun(str(tmp_path)) is None
        (tmp_path / "Allrun").write_text(HEAD + "echo nothing\nrunApplication blockMesh\n")
        assert ar.read_group_allrun(str(tmp_path)) is None

    def test_allrun_parallel_can_be_asked_for(self, tmp_path):
        _case(tmp_path, "a", Allrun="runApplication blockMesh\n")
        (tmp_path / "Allrun").write_text(HEAD + "(cd a && ./Allrun)\n")
        (tmp_path / "Allrun-parallel").write_text(HEAD + "(cd a && runParallel icoFoam)\n")
        plan = ar.read_group_allrun(str(tmp_path), "Allrun-parallel")
        assert [(r.step.app, r.step.kind) for r in plan.rows] == [("icoFoam", ar.PARALLEL)]


class TestStates:
    def test_each_row_reads_its_own_cases_log(self, group):
        plan = ar.read_group_allrun(str(group))
        _done(group / "floatingBody", "blockMesh", "topoSet", "subsetMesh")
        _done(group / "background", "blockMesh")
        states = [s.state for s in ar.group_states(plan)]
        assert states == [ar.DONE] * 4 + [ar.NOT_RUN] * 2 + [""] + [ar.NOT_RUN] * 2

    def test_a_donor_remeshed_after_the_merge_makes_the_merge_outdated(self, group):
        """The reason to look across cases: neither case's own steps show it."""
        plan = ar.read_group_allrun(str(group))
        _done(group / "floatingBody", "topoSet", "subsetMesh", when=1000)
        _done(group / "background", "blockMesh", "mergeMeshes", "topoSet", "setFields", when=2000)
        _done(group / "floatingBody", "blockMesh", when=3000)   # run again, later
        statuses = ar.group_states(plan)
        assert statuses[0].suspect == ""
        assert {s.suspect for s in statuses[1:6]} == {ar.SUSPECT_OUTDATED}
        # Within the background case alone nothing looks wrong.
        own = ar.step_states(str(group / "background"), ar.read_allrun(str(group / "background")))
        assert all(s.suspect == "" for s in own)

    def test_a_failed_donor_step_taints_the_other_cases_steps(self, group):
        plan = ar.read_group_allrun(str(group))
        _done(group / "floatingBody", "blockMesh", "subsetMesh")
        (group / "floatingBody" / "log.topoSet").write_text("--> FOAM FATAL ERROR:\nboom\n")
        _done(group / "background", "blockMesh", "mergeMeshes")
        statuses = ar.group_states(plan)
        assert statuses[1].state == ar.FAILED
        assert statuses[4].suspect == ar.SUSPECT_AFTER_FAILURE

    def test_running_is_told_per_case(self, group):
        plan = ar.read_group_allrun(str(group))
        (group / "background" / "log.blockMesh").write_text("Starting\n")
        (group / "floatingBody" / "log.blockMesh").write_text("Starting\n")
        writing = {str(group / "background"): {"log.blockMesh"}, str(group / "floatingBody"): set()}
        statuses = ar.group_states(plan, lambda case: writing[case])
        assert (statuses[0].state, statuses[3].state) == (ar.INCOMPLETE, ar.RUNNING)


@pytest.mark.skipif(not V2606.is_dir(), reason="needs the OpenFOAM v2606 tutorials")
class TestV2606Tutorials:
    @pytest.mark.parametrize("folder, cases, steps", [
        ("multiphase/overInterDyMFoam/rigidBodyHull", ["overset-1", "overset-2", "background"], 28),
        ("incompressible/overPimpleDyMFoam/cylinder", ["cylinderMesh", "cylinderAndBackground"], 10),
        ("incompressible/overSimpleFoam/aeroFoil",
         ["aeroFoil_snappyHexMesh", "aeroFoil_overset", "background_snappyHexMesh",
          "background_overset"], 14),
    ])
    def test_overset_groups(self, folder, cases, steps):
        plan = ar.read_group_allrun(str(V2606 / folder))
        assert [os.path.basename(c) for c in plan.cases] == cases
        assert len(plan.rows) == steps

    def test_a_folder_whose_script_loops_over_a_variable(self):
        assert ar.read_group_allrun(str(V2606 / "incompressible/icoFoam/cavity")) is None
