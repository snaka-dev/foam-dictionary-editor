# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""services/post_process.py: running function objects on existing results."""
from __future__ import annotations

import pytest

from services.post_process import (
    ALL_FUNCTIONS,
    invocation,
    is_openfoam_solver,
    is_valid_function,
    needs_solver,
    post_process_command,
    post_process_tool,
)
from services.tool_options import POST_PROCESS_SPEC, build_command


def test_the_tool_comes_from_the_installation(tmp_path):
    for name in ("postProcess", "foamPostProcess"):
        (tmp_path / name / "applications" / "utilities" / "postProcessing" / name).mkdir(parents=True)
    assert post_process_tool(str(tmp_path / "postProcess")) == "postProcess"
    assert post_process_tool(str(tmp_path / "foamPostProcess")) == "foamPostProcess"
    assert post_process_tool(None) == "postProcess"


@pytest.mark.parametrize(
    "func, ok",
    [("probes", True), ("mag(U)", True), ("residuals(p, U)", True), ("", False),
     ("a;rm -rf x", False), ("$(x)", False), ("2x", False)],
)
def test_function_names(func, ok):
    assert is_valid_function(func) is ok


class TestNeedsSolver:
    def test_by_template_name(self, tmp_path):
        assert needs_solver(str(tmp_path), "yPlus")
        assert needs_solver(str(tmp_path), "forcesIncompressible")  # prefix
        assert not needs_solver(str(tmp_path), "probes")
        assert not needs_solver(str(tmp_path), "mag(U)")
        # No -func: plain postProcess would load no fields at all.
        assert needs_solver(str(tmp_path), ALL_FUNCTIONS)

    def test_by_the_files_own_type(self, tmp_path):
        (tmp_path / "system").mkdir()
        (tmp_path / "system" / "liftOnWing").write_text("type forceCoeffs;\npatches (wing);\n")
        assert needs_solver(str(tmp_path), "liftOnWing")

    def test_by_the_template_the_file_includes(self, tmp_path):
        (tmp_path / "system").mkdir()
        (tmp_path / "system" / "drag").write_text(
            '#includeEtc "caseDicts/postProcessing/forces/forcesIncompressible.cfg"\n'
            "patches (wing);\n"
        )
        assert needs_solver(str(tmp_path), "drag")


class TestInvocation:
    def test_plain(self):
        assert invocation("postProcess", False, "simpleFoam", None) == ["postProcess"]
        assert invocation("foamPostProcess", False, "foamRun", "fluid") == ["foamPostProcess"]

    def test_through_the_solver_opencfd_and_foundation_up_to_10(self):
        assert invocation("postProcess", True, "simpleFoam", None) == ["simpleFoam", "-postProcess"]
        assert invocation("postProcess", True, None, None) is None

    def test_through_the_solver_foundation_11_and_later(self):
        assert invocation("foamPostProcess", True, "foamRun", "incompressibleFluid") == [
            "foamPostProcess", "-solver", "incompressibleFluid"
        ]
        assert invocation("foamPostProcess", True, "foamRun", None) is None


def test_build_command_lead_and_log():
    import dataclasses

    spec = dataclasses.replace(POST_PROCESS_SPEC, name="simpleFoam")
    cmd = build_command(
        spec, {"-latestTime": True}, lead=("-postProcess", "-func", "yPlus"),
        log_name="log.postProcess",
    )
    # Never log.simpleFoam: that is the solver's own log.
    assert cmd == "simpleFoam -postProcess -func yPlus -latestTime 2>&1 | tee log.postProcess"
    assert build_command(spec, {}, lead=("-func", "mag(U)")).startswith(
        "simpleFoam -func 'mag(U)'"
    )


def test_post_process_command(tmp_path):
    opencfd, foundation = tmp_path / "v2606", tmp_path / "OpenFOAM-12"
    for inst, tool in ((opencfd, "postProcess"), (foundation, "foamPostProcess")):
        (inst / "applications" / "utilities" / "postProcessing" / tool).mkdir(parents=True)
    assert post_process_tool(str(opencfd)) == "postProcess"
    assert post_process_tool(str(foundation)) == "foamPostProcess"
    case = tmp_path / "case"
    (case / "0").mkdir(parents=True)
    assert post_process_command(str(opencfd), str(case)) == ""  # no results yet
    (case / "0.5").mkdir()
    assert post_process_command(str(foundation), str(case)) == (
        "foamPostProcess -func {name} -latestTime"
    )
    for n in range(4):  # a later time only in the processors
        (case / f"processor{n}" / "1").mkdir(parents=True)
    assert post_process_command(str(opencfd), str(case)) == (
        "mpirun -np 4 postProcess -func {name} -latestTime -parallel"
    )


# ── controlDict's application is the first word of a command line ────────────

def _installation(tmp_path):
    """An installation with one solver, one solver library, one utility and
    (Foundation style) one solver module."""
    inst = tmp_path / "inst"
    for rel, files in (
        ("applications/solvers/incompressible/simpleFoam", "EXE = $(FOAM_APPBIN)/simpleFoam\n"),
        ("applications/solvers/incompressible/pimpleFoam/SRF", "x.C\nEXE = $(FOAM_APPBIN)/SRFPimpleFoam\n"),
        ("applications/solvers/compressible/BCs", "bc.C\nLIB = $(FOAM_LIBBIN)/libBCs\n"),
        ("applications/utilities/mesh/blockMesh", "blockMesh.C\nEXE = $(FOAM_APPBIN)/blockMesh\n"),
        ("applications/modules/incompressibleFluid", "m.C\nLIB = $(FOAM_LIBBIN)/libincompressibleFluid\n"),
    ):
        (inst / rel / "Make").mkdir(parents=True)
        (inst / rel / "Make" / "files").write_text(files, encoding="utf-8")
    return str(inst)


class TestIsOpenfoamSolver:
    def test_only_a_solver_of_the_installation_counts(self, tmp_path):
        inst, home = _installation(tmp_path), str(tmp_path / "home")
        assert is_openfoam_solver("simpleFoam", inst, home)
        assert is_openfoam_solver("SRFPimpleFoam", inst, home)  # named by EXE, not its folder
        assert is_openfoam_solver("incompressibleFluid", inst, home)  # a solver module
        for other in ("blockMesh", "BCs", "SRF", "rm", "python3", "reboot", "", None):
            assert not is_openfoam_solver(other, inst, home), other

    def test_a_well_formed_name_is_not_enough_without_an_installation(self, tmp_path):
        assert not is_openfoam_solver("simpleFoam", None, str(tmp_path / "home"))

    def test_a_solver_the_user_compiled_counts(self, tmp_path):
        home = tmp_path / "home"
        bin_dir = home / "OpenFOAM" / "me-v2606" / "platforms" / "linux64GccDPInt32Opt" / "bin"
        bin_dir.mkdir(parents=True)
        exe = bin_dir / "myIcoFoam"
        exe.write_text("", encoding="utf-8")
        exe.chmod(0o755)
        assert is_openfoam_solver("myIcoFoam", None, str(home))
        assert not is_openfoam_solver("otherFoam", None, str(home))

    def test_a_whole_installation_under_home_is_not_the_users_own_bin(self, tmp_path):
        home = tmp_path / "home"
        bin_dir = home / "OpenFOAM" / "OpenFOAM-v2206" / "platforms" / "linux64" / "bin"
        bin_dir.mkdir(parents=True)
        exe = bin_dir / "foamDictionary"
        exe.write_text("", encoding="utf-8")
        exe.chmod(0o755)
        assert not is_openfoam_solver("foamDictionary", None, str(home))


@pytest.mark.parametrize(
    "hostile",
    ["touch x;", "$(id)", "a b", "`id`", "simpleFoam\nid", "-rf", "a|b", "a&&b", "'x'"],
)
def test_an_application_that_is_not_a_plain_name_is_not_run(tmp_path, hostile):
    assert invocation("postProcess", True, hostile, None) is None
    assert invocation("foamPostProcess", True, None, hostile) is None
    (tmp_path / "1").mkdir()
    command = post_process_command(None, str(tmp_path), "yPlus", hostile, hostile)
    assert command == "postProcess -func yPlus -latestTime"


@pytest.mark.parametrize("program", ["rm", "reboot", "python3", "blockMesh"])
def test_a_program_that_is_not_a_solver_is_not_run(tmp_path, program):
    """Any program on the PATH has a well-formed name."""
    inst = _installation(tmp_path)
    case = tmp_path / "case"
    (case / "1").mkdir(parents=True)
    command = post_process_command(inst, str(case), "yPlus", program, None)
    assert command == "postProcess -func yPlus -latestTime"


def test_a_solver_of_the_installation_still_runs_the_function(tmp_path):
    inst = _installation(tmp_path)
    case = tmp_path / "case"
    (case / "1").mkdir(parents=True)
    command = post_process_command(inst, str(case), "yPlus", "simpleFoam", None)
    assert command == "simpleFoam -postProcess -func yPlus -latestTime"
