# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
import os
import time
from pathlib import Path

import pytest

from services.case_loader import (
    FIELD_DIRS,
    PHASE_FILE_BASES,
    REGION_CONSTANT_FILES,
    REGION_SYSTEM_FILES,
    TARGET_FILES,
    detect_poly_mesh,
    detect_regions,
    detect_time_dirs,
    is_openfoam_case,
    list_case_files,
    list_directory_files,
    list_region_files,
)

# ── TARGET_FILES: files that exist are returned ───────────────────────────────

class TestTargetFiles:
    def test_target_file_included_when_exists(self, tmp_path):
        """An existing file defined in TARGET_FILES is included in the result"""
        (tmp_path / "system").mkdir()
        (tmp_path / "system" / "blockMeshDict").write_text("FoamFile{}", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "system" / "blockMeshDict") in files

    def test_target_file_not_included_when_missing(self, tmp_path):
        """A file defined in TARGET_FILES but absent on disk is not included"""
        (tmp_path / "system").mkdir()
        # do not create blockMeshDict
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "system" / "blockMeshDict") not in files

    def test_all_existing_target_files_are_included(self, tmp_path):
        """All existing TARGET_FILES are included when multiple files are present"""
        (tmp_path / "system").mkdir()
        (tmp_path / "constant").mkdir()
        (tmp_path / "system" / "fvSchemes").write_text("", encoding="utf-8")
        (tmp_path / "system" / "fvSolution").write_text("", encoding="utf-8")
        (tmp_path / "constant" / "transportProperties").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "system" / "fvSchemes") in files
        assert str(tmp_path / "system" / "fvSolution") in files
        assert str(tmp_path / "constant" / "transportProperties") in files

    def test_empty_case_returns_empty_list(self, tmp_path):
        """An empty case directory returns an empty list"""
        files = list_case_files(str(tmp_path))
        assert files == []

    def test_standalone_sampling_dicts_are_targets(self):
        """The sampling-overlay standalone dicts are listed target files."""
        for name in ("sample", "probes", "surfaces", "singleGraph"):
            assert f"system/{name}" in TARGET_FILES


# ── FIELD_DIRS: field files under 0/ and 0.orig/ ─────────────────────────────

class TestFieldDirs:
    def test_field_files_in_0_dir_are_included(self, tmp_path):
        """Files in the 0/ directory are included"""
        field_dir = tmp_path / "0"
        field_dir.mkdir()
        (field_dir / "U").write_text("", encoding="utf-8")
        (field_dir / "p").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(field_dir / "U") in files
        assert str(field_dir / "p") in files

    def test_field_files_in_0_orig_dir_are_included(self, tmp_path):
        """Files in the 0.orig/ directory are included"""
        field_dir = tmp_path / "0.orig"
        field_dir.mkdir()
        (field_dir / "T").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(field_dir / "T") in files

    def test_field_dir_not_exist_does_not_raise(self, tmp_path):
        """Missing 0/ or 0.orig/ directories do not raise an error"""
        files = list_case_files(str(tmp_path))
        assert isinstance(files, list)

    def test_field_files_sorted_alphabetically(self, tmp_path):
        """Field files in 0/ are sorted alphabetically"""
        field_dir = tmp_path / "0"
        field_dir.mkdir()
        for name in ["p_rgh", "alpha.water", "U", "T"]:
            (field_dir / name).write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        field_files = [f for f in files if str(field_dir) in f]
        names = [Path(f).name for f in field_files]
        assert names == sorted(names, key=lambda n: n.lower())

    def test_subdirectory_inside_field_dir_is_excluded(self, tmp_path):
        """Subdirectories inside 0/ are not included"""
        field_dir = tmp_path / "0"
        field_dir.mkdir()
        subdir = field_dir / "subdir"
        subdir.mkdir()
        (field_dir / "p").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(subdir) not in files
        assert str(field_dir / "p") in files

    def test_both_0_and_0_orig_files_included(self, tmp_path):
        """Files from both 0/ and 0.orig/ are included when both directories exist"""
        (tmp_path / "0").mkdir()
        (tmp_path / "0.orig").mkdir()
        (tmp_path / "0" / "U").write_text("", encoding="utf-8")
        (tmp_path / "0.orig" / "U").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "0" / "U") in files
        assert str(tmp_path / "0.orig" / "U") in files


# ── Combined: TARGET_FILES and FIELD_DIRS together ────────────────────────────

class TestCombined:
    def test_target_files_and_field_files_coexist(self, tmp_path):
        """Both target files and field files are included together"""
        (tmp_path / "system").mkdir()
        (tmp_path / "constant").mkdir()
        (tmp_path / "0").mkdir()
        (tmp_path / "system" / "controlDict").write_text("", encoding="utf-8")
        (tmp_path / "constant" / "g").write_text("", encoding="utf-8")
        (tmp_path / "0" / "p").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "system" / "controlDict") in files
        assert str(tmp_path / "constant" / "g") in files
        assert str(tmp_path / "0" / "p") in files

    def test_unrelated_files_not_included(self, tmp_path):
        """Files not matching TARGET_FILES or FIELD_DIRS are excluded"""
        (tmp_path / "system").mkdir()
        (tmp_path / "system" / "unknownFile").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "system" / "unknownFile") not in files

    def test_returns_list_type(self, tmp_path):
        """The return value is always a list"""
        result = list_case_files(str(tmp_path))
        assert isinstance(result, list)

    def test_no_duplicates_in_result(self, tmp_path):
        """The result list contains no duplicates"""
        (tmp_path / "system").mkdir()
        (tmp_path / "system" / "fvSchemes").write_text("", encoding="utf-8")
        (tmp_path / "0").mkdir()
        (tmp_path / "0" / "U").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert len(files) == len(set(files))


# ── Constants: validate TARGET_FILES and FIELD_DIRS values ───────────────────

class TestConstants:
    def test_target_files_contains_key_dicts(self):
        """TARGET_FILES contains the key dictionary files"""
        assert "system/controlDict" in TARGET_FILES
        assert "system/fvSchemes" in TARGET_FILES
        assert "system/fvSolution" in TARGET_FILES
        assert "constant/transportProperties" in TARGET_FILES

    def test_field_dirs_contains_0_and_0_orig(self):
        """FIELD_DIRS contains '0' and '0.orig'"""
        assert "0" in FIELD_DIRS
        assert "0.orig" in FIELD_DIRS

    def test_target_files_all_have_subdir(self):
        """Every entry in TARGET_FILES has a subdirectory prefix"""
        for entry in TARGET_FILES:
            assert "/" in entry, f"'{entry}' must include a subdirectory prefix"

    def test_target_files_no_duplicates(self):
        """TARGET_FILES has no duplicate entries"""
        assert len(TARGET_FILES) == len(set(TARGET_FILES))

    def test_target_files_contains_new_system_entries(self):
        """TARGET_FILES contains newly added system dictionary files"""
        assert "system/snappyHexMeshDict" in TARGET_FILES
        assert "system/surfaceFeatureExtractDict" in TARGET_FILES
        assert "system/fvOptions" in TARGET_FILES
        assert "system/createBafflesDict" in TARGET_FILES

    def test_target_files_contains_new_constant_entries(self):
        """TARGET_FILES contains newly added constant dictionary files"""
        assert "constant/thermophysicalProperties" in TARGET_FILES
        assert "constant/dynamicMeshDict" in TARGET_FILES
        assert "constant/kinematicCloudProperties" in TARGET_FILES
        assert "constant/regionProperties" in TARGET_FILES

    @pytest.mark.parametrize("subdir", ["system", "constant"])
    def test_target_files_sorted_within_each_subdir(self, subdir):
        """Each half of TARGET_FILES is alphabetical, so additions land somewhere.

        Case-insensitive: PDRblockMeshDict and MRFProperties sort by their word,
        not by their capitals.
        """
        names = [e.split("/", 1)[1] for e in TARGET_FILES if e.startswith(f"{subdir}/")]
        assert names == sorted(names, key=str.lower)

    def test_region_lists_are_drawn_from_target_files(self):
        """A region-only name would be a name nothing else in the app knows.

        The per-region lists name files inside system/<region>/ and
        constant/<region>/, which are the same dictionaries as at the case root.
        Keeping them a subset means one place to add a dictionary, not three.
        """
        system_names = {e.split("/", 1)[1] for e in TARGET_FILES if e.startswith("system/")}
        constant_names = {e.split("/", 1)[1] for e in TARGET_FILES if e.startswith("constant/")}
        assert set(REGION_SYSTEM_FILES) <= system_names
        assert set(REGION_CONSTANT_FILES) <= constant_names
        assert set(PHASE_FILE_BASES) <= constant_names

    def test_non_dictionary_data_files_are_not_listed(self):
        """Chemkin inputs and READMEs sit beside the dictionaries but are not ones.

        `constant/foam.inp` / `foam.dat` are Chemkin-format data, not OpenFOAM
        dictionaries; a sweep of the tutorial trees turns them up next to the
        real entries, so the exclusion is worth pinning.
        """
        for entry in ("constant/foam", "system/README", "constant/README"):
            assert entry not in TARGET_FILES


class TestForkRenamePairs:
    """Both spellings of a renamed dictionary must be listed, not just the older.

    FoDE serves both forks, and a name absent from these lists is unreachable in
    the app rather than merely unhelped. Foundation v8 renamed
    constant/turbulenceProperties to constant/momentumTransport, v9 split
    fvOptions into constant/fvModels + system/fvConstraints, and v10 folded
    constant/transportProperties and constant/thermophysicalProperties into
    constant/physicalProperties — so a Foundation v10+ case once opened with no
    transport or thermophysical dictionary offered at all.
    """

    #: (pre-rename, post-rename) as they appear in TARGET_FILES.
    TARGET_PAIRS = [
        ("constant/turbulenceProperties", "constant/momentumTransport"),
        ("constant/transportProperties", "constant/physicalProperties"),
        ("constant/thermophysicalProperties", "constant/physicalProperties"),
        ("constant/fvOptions", "constant/fvModels"),
        ("system/fvOptions", "system/fvConstraints"),
    ]

    @pytest.mark.parametrize(("old", "new"), TARGET_PAIRS)
    def test_both_spellings_in_target_files(self, old, new):
        assert old in TARGET_FILES
        assert new in TARGET_FILES

    @pytest.mark.parametrize(
        ("old", "new"),
        [
            ("turbulenceProperties", "momentumTransport"),
            ("thermophysicalProperties", "physicalProperties"),
            ("fvOptions", "fvModels"),
        ],
    )
    def test_both_spellings_in_region_constant_files(self, old, new):
        assert old in REGION_CONSTANT_FILES
        assert new in REGION_CONSTANT_FILES

    def test_region_system_files_cover_fv_constraints(self):
        assert "fvOptions" in REGION_SYSTEM_FILES
        assert "fvConstraints" in REGION_SYSTEM_FILES

    @pytest.mark.parametrize(
        ("old", "new"),
        [
            ("turbulenceProperties", "momentumTransport"),
            ("thermophysicalProperties", "physicalProperties"),
        ],
    )
    def test_both_spellings_in_phase_file_bases(self, old, new):
        """Foundation spells phase variants momentumTransport.air, and so on."""
        assert old in PHASE_FILE_BASES
        assert new in PHASE_FILE_BASES

    def test_foundation_v10_case_lists_its_dictionaries(self, tmp_path):
        """A Foundation v10+ case shape: renamed names, plus phase variants."""
        (tmp_path / "system").mkdir()
        (tmp_path / "constant").mkdir()
        names = [
            "constant/momentumTransport",
            "constant/momentumTransport.air",
            "constant/physicalProperties",
            "constant/physicalProperties.water",
            "constant/fvModels",
            "system/fvConstraints",
        ]
        for rel in names:
            (tmp_path / rel).write_text("FoamFile{}", encoding="utf-8")

        files = list_case_files(str(tmp_path))

        for rel in names:
            assert str(tmp_path / rel) in files


class TestRootScripts:
    def test_all_scripts_listed(self, tmp_path):
        """Case-root All* scripts (Allrun, Allrun.pre, Allclean) are listed"""
        (tmp_path / "system").mkdir()
        for name in ("Allrun", "Allrun.pre", "Allclean"):
            (tmp_path / name).write_text("#!/bin/sh\n", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        for name in ("Allrun", "Allrun.pre", "Allclean"):
            assert str(tmp_path / name) in files

    def test_all_prefixed_directory_ignored(self, tmp_path):
        """A directory whose name matches All* is not listed"""
        (tmp_path / "Allrun.d").mkdir()
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "Allrun.d") not in files

    def test_other_root_files_not_listed(self, tmp_path):
        """Non-All* case-root files (logs, .foam) stay hidden"""
        (tmp_path / "system").mkdir()
        (tmp_path / "log.blockMesh").write_text("", encoding="utf-8")
        (tmp_path / "case.foam").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "log.blockMesh") not in files
        assert str(tmp_path / "case.foam") not in files

    def test_case_without_scripts_unchanged(self, tmp_path):
        """A case with no All* scripts lists only its dictionary files"""
        (tmp_path / "system").mkdir()
        (tmp_path / "system" / "controlDict").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert files == [str(tmp_path / "system" / "controlDict")]


class TestIsOpenfoamCase:
    def test_both_dirs_present(self, tmp_path):
        (tmp_path / "system").mkdir()
        (tmp_path / "constant").mkdir()
        assert is_openfoam_case(str(tmp_path)) is True

    def test_only_system_present(self, tmp_path):
        (tmp_path / "system").mkdir()
        assert is_openfoam_case(str(tmp_path)) is True

    def test_only_constant_present(self, tmp_path):
        (tmp_path / "constant").mkdir()
        assert is_openfoam_case(str(tmp_path)) is True

    def test_neither_dir_present(self, tmp_path):
        assert is_openfoam_case(str(tmp_path)) is False

    def test_system_file_not_dir(self, tmp_path):
        (tmp_path / "system").write_text("not a dir", encoding="utf-8")
        assert is_openfoam_case(str(tmp_path)) is False

    def test_empty_directory(self, tmp_path):
        assert is_openfoam_case(str(tmp_path)) is False


# ── extra_files: user-specified additional files ──────────────────────────────

class TestExtraFiles:
    def test_extra_file_included_when_exists(self, tmp_path):
        """An extra file on disk is included when passed via extra_files"""
        (tmp_path / "system").mkdir()
        (tmp_path / "system" / "myCustomDict").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path), extra_files=["system/myCustomDict"])
        assert str(tmp_path / "system" / "myCustomDict") in files

    def test_extra_file_not_included_when_missing(self, tmp_path):
        """An extra file absent on disk is not included even if listed"""
        (tmp_path / "system").mkdir()
        files = list_case_files(str(tmp_path), extra_files=["system/myCustomDict"])
        assert str(tmp_path / "system" / "myCustomDict") not in files

    def test_extra_file_not_duplicated_if_already_in_target(self, tmp_path):
        """Passing a TARGET_FILES entry as extra_files does not produce a duplicate"""
        (tmp_path / "system").mkdir()
        (tmp_path / "system" / "controlDict").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path), extra_files=["system/controlDict"])
        assert files.count(str(tmp_path / "system" / "controlDict")) == 1

    def test_none_extra_files_behaves_like_no_extras(self, tmp_path):
        """Passing extra_files=None gives the same result as not passing it"""
        (tmp_path / "system").mkdir()
        (tmp_path / "system" / "controlDict").write_text("", encoding="utf-8")
        assert list_case_files(str(tmp_path)) == list_case_files(str(tmp_path), extra_files=None)

    def test_multiple_extra_files(self, tmp_path):
        """Multiple extra files are all included when they exist"""
        (tmp_path / "system").mkdir()
        (tmp_path / "system" / "dictA").write_text("", encoding="utf-8")
        (tmp_path / "system" / "dictB").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path), extra_files=["system/dictA", "system/dictB"])
        assert str(tmp_path / "system" / "dictA") in files
        assert str(tmp_path / "system" / "dictB") in files


# ── extra_dirs: user-specified additional directories ─────────────────────────

class TestExtraDirs:
    def test_flat_scan_includes_direct_files(self, tmp_path):
        """Non-recursive extra dir includes files directly inside it."""
        d = tmp_path / "validation"
        d.mkdir()
        (d / "myFile").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path), extra_dirs=[("validation", False)])
        assert str(d / "myFile") in files

    def test_flat_scan_excludes_subdir_files(self, tmp_path):
        """Non-recursive extra dir does not include files in subdirectories."""
        d = tmp_path / "validation"
        (d / "sub").mkdir(parents=True)
        (d / "sub" / "deep").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path), extra_dirs=[("validation", False)])
        assert str(d / "sub" / "deep") not in files

    def test_recursive_scan_includes_subdir_files(self, tmp_path):
        """Recursive extra dir includes files in subdirectories."""
        d = tmp_path / "validation"
        (d / "sub").mkdir(parents=True)
        (d / "sub" / "deep").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path), extra_dirs=[("validation", True)])
        assert str(d / "sub" / "deep") in files

    def test_recursive_scan_includes_direct_files_too(self, tmp_path):
        """Recursive extra dir also includes files directly inside it."""
        d = tmp_path / "validation"
        d.mkdir()
        (d / "top").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path), extra_dirs=[("validation", True)])
        assert str(d / "top") in files

    def test_missing_extra_dir_is_skipped(self, tmp_path):
        """A non-existent extra dir entry does not raise."""
        files = list_case_files(str(tmp_path), extra_dirs=[("nonexistent", True)])
        assert files == []

    def test_no_duplicates_across_dirs(self, tmp_path):
        """Files are not duplicated when the same path appears in multiple sources."""
        d = tmp_path / "validation"
        d.mkdir()
        (d / "f").write_text("", encoding="utf-8")
        files = list_case_files(
            str(tmp_path),
            extra_dirs=[("validation", False), ("validation", True)],
        )
        assert files.count(str(d / "f")) == 1

    def test_flat_scan_excludes_dotfiles(self, tmp_path):
        """Hidden files are skipped by a non-recursive extra dir scan."""
        (tmp_path / ".foam-editor-files.json").write_text("{}", encoding="utf-8")
        (tmp_path / "visible").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path), extra_dirs=[(".", False)])
        assert str(tmp_path / "visible") in files
        assert str(tmp_path / ".foam-editor-files.json") not in files

    def test_recursive_scan_excludes_dotfiles_and_hidden_dirs(self, tmp_path):
        """Hidden files and files inside hidden directories are skipped recursively."""
        d = tmp_path / "validation"
        (d / ".git").mkdir(parents=True)
        (d / ".git" / "config").write_text("", encoding="utf-8")
        (d / ".hidden").write_text("", encoding="utf-8")
        (d / "shown").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path), extra_dirs=[("validation", True)])
        assert str(d / "shown") in files
        assert str(d / ".hidden") not in files
        assert str(d / ".git" / "config") not in files


# ── list_directory_files ──────────────────────────────────────────────────────

class TestListDirectoryFiles:
    def test_returns_files_in_subdir(self, tmp_path):
        """Returns absolute paths of files directly inside the subdirectory"""
        (tmp_path / "system").mkdir()
        (tmp_path / "system" / "controlDict").write_text("", encoding="utf-8")
        (tmp_path / "system" / "fvSchemes").write_text("", encoding="utf-8")
        result = list_directory_files(str(tmp_path), "system")
        assert str(tmp_path / "system" / "controlDict") in result
        assert str(tmp_path / "system" / "fvSchemes") in result

    def test_missing_subdir_returns_empty(self, tmp_path):
        """Returns an empty list when the subdirectory does not exist"""
        assert list_directory_files(str(tmp_path), "nonexistent") == []

    def test_subdirectories_excluded(self, tmp_path):
        """Subdirectories inside the scanned directory are not returned"""
        (tmp_path / "system").mkdir()
        (tmp_path / "system" / "nested").mkdir()
        (tmp_path / "system" / "controlDict").write_text("", encoding="utf-8")
        result = list_directory_files(str(tmp_path), "system")
        assert str(tmp_path / "system" / "nested") not in result

    def test_results_sorted_alphabetically(self, tmp_path):
        """Results are sorted alphabetically by file name (case-insensitive)"""
        (tmp_path / "system").mkdir()
        for name in ["zFile", "aFile", "MFile"]:
            (tmp_path / "system" / name).write_text("", encoding="utf-8")
        result = list_directory_files(str(tmp_path), "system")
        names = [Path(f).name for f in result]
        assert names == sorted(names, key=str.lower)

    def test_dotfiles_excluded(self, tmp_path):
        """Hidden files are never returned (e.g. the app's own config at case root)"""
        (tmp_path / ".foam-editor-files.json").write_text("{}", encoding="utf-8")
        (tmp_path / "log.blockMesh").write_text("", encoding="utf-8")
        result = list_directory_files(str(tmp_path), ".")
        names = [Path(f).name for f in result]
        assert "log.blockMesh" in names
        assert ".foam-editor-files.json" not in names


# ── detect_regions ────────────────────────────────────────────────────────────

class TestDetectRegions:
    def test_no_regions_in_single_region_case(self, tmp_path):
        (tmp_path / "system").mkdir()
        (tmp_path / "system" / "controlDict").write_text("", encoding="utf-8")
        assert detect_regions(str(tmp_path)) == []

    def test_detects_region_subdirs(self, tmp_path):
        (tmp_path / "system").mkdir()
        (tmp_path / "system" / "region1").mkdir()
        (tmp_path / "system" / "region2").mkdir()
        regions = detect_regions(str(tmp_path))
        assert "region1" in regions
        assert "region2" in regions

    def test_regions_sorted(self, tmp_path):
        (tmp_path / "system").mkdir()
        (tmp_path / "system" / "water").mkdir()
        (tmp_path / "system" / "air").mkdir()
        assert detect_regions(str(tmp_path)) == ["air", "water"]

    def test_no_system_dir_returns_empty(self, tmp_path):
        assert detect_regions(str(tmp_path)) == []

    def test_files_in_system_not_counted_as_regions(self, tmp_path):
        (tmp_path / "system").mkdir()
        (tmp_path / "system" / "controlDict").write_text("", encoding="utf-8")
        assert detect_regions(str(tmp_path)) == []


# ── list_region_files ─────────────────────────────────────────────────────────

class TestListRegionFiles:
    def _make_region(self, tmp_path, region: str):
        (tmp_path / "system" / region).mkdir(parents=True)
        (tmp_path / "constant" / region).mkdir(parents=True)
        (tmp_path / "system" / region / "fvSchemes").write_text("", encoding="utf-8")
        (tmp_path / "system" / region / "fvSolution").write_text("", encoding="utf-8")
        (tmp_path / "constant" / region / "thermophysicalProperties").write_text("", encoding="utf-8")
        (tmp_path / "constant" / region / "turbulenceProperties").write_text("", encoding="utf-8")

    def test_returns_existing_region_files(self, tmp_path):
        self._make_region(tmp_path, "fluid")
        files = list_region_files(str(tmp_path), ["fluid"])
        assert str(tmp_path / "system" / "fluid" / "fvSchemes") in files
        assert str(tmp_path / "constant" / "fluid" / "thermophysicalProperties") in files

    def test_missing_files_not_included(self, tmp_path):
        (tmp_path / "system" / "fluid").mkdir(parents=True)
        (tmp_path / "constant" / "fluid").mkdir(parents=True)
        (tmp_path / "system" / "fluid" / "fvSchemes").write_text("", encoding="utf-8")
        files = list_region_files(str(tmp_path), ["fluid"])
        assert str(tmp_path / "system" / "fluid" / "fvSolution") not in files

    def test_multiple_regions(self, tmp_path):
        self._make_region(tmp_path, "region1")
        self._make_region(tmp_path, "region2")
        files = list_region_files(str(tmp_path), ["region1", "region2"])
        assert str(tmp_path / "system" / "region1" / "fvSchemes") in files
        assert str(tmp_path / "system" / "region2" / "fvSchemes") in files

    def test_empty_regions_list(self, tmp_path):
        assert list_region_files(str(tmp_path), []) == []

    def test_region_system_files_contains_decompose(self):
        assert "decomposeParDict" in REGION_SYSTEM_FILES

    def test_region_constant_files_defined(self):
        assert "thermophysicalProperties" in REGION_CONSTANT_FILES
        assert "turbulenceProperties" in REGION_CONSTANT_FILES


# ── phase files (_list_phase_files via list_case_files) ───────────────────────

class TestPhaseFiles:
    def test_phase_variants_included(self, tmp_path):
        (tmp_path / "constant").mkdir()
        (tmp_path / "constant" / "thermophysicalProperties").write_text("", encoding="utf-8")
        (tmp_path / "constant" / "thermophysicalProperties.air").write_text("", encoding="utf-8")
        (tmp_path / "constant" / "thermophysicalProperties.liquid").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "constant" / "thermophysicalProperties.air") in files
        assert str(tmp_path / "constant" / "thermophysicalProperties.liquid") in files

    def test_phase_file_not_duplicated_with_base(self, tmp_path):
        (tmp_path / "constant").mkdir()
        (tmp_path / "constant" / "thermophysicalProperties").write_text("", encoding="utf-8")
        (tmp_path / "constant" / "thermophysicalProperties.air").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert files.count(str(tmp_path / "constant" / "thermophysicalProperties")) == 1

    def test_turbulence_properties_phase_variants(self, tmp_path):
        (tmp_path / "constant").mkdir()
        (tmp_path / "constant" / "turbulenceProperties.gas").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "constant" / "turbulenceProperties.gas") in files

    def test_unrelated_dot_files_not_included(self, tmp_path):
        (tmp_path / "constant").mkdir()
        (tmp_path / "constant" / "someOtherDict.air").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "constant" / "someOtherDict.air") not in files

    def test_phase_file_bases_defined(self):
        assert "thermophysicalProperties" in PHASE_FILE_BASES
        assert "turbulenceProperties" in PHASE_FILE_BASES


# ── list_case_files: multiRegion ──────────────────────────────────────────────

class TestMultiRegionCaseFiles:
    def _make_multiregion_case(self, tmp_path):
        """Create a minimal chtMultiRegionFoam-like case structure."""
        (tmp_path / "system").mkdir()
        (tmp_path / "constant").mkdir()
        (tmp_path / "system" / "controlDict").write_text("", encoding="utf-8")
        for region in ("fluid", "solid"):
            (tmp_path / "system" / region).mkdir()
            (tmp_path / "constant" / region).mkdir()
            (tmp_path / "system" / region / "fvSchemes").write_text("", encoding="utf-8")
            (tmp_path / "system" / region / "fvSolution").write_text("", encoding="utf-8")
            (tmp_path / "constant" / region / "thermophysicalProperties").write_text("", encoding="utf-8")
            (tmp_path / "constant" / region / "turbulenceProperties").write_text("", encoding="utf-8")
        (tmp_path / "constant" / "regionProperties").write_text("", encoding="utf-8")

    def test_multiregion_files_included(self, tmp_path):
        self._make_multiregion_case(tmp_path)
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "system" / "fluid" / "fvSchemes") in files
        assert str(tmp_path / "system" / "solid" / "fvSchemes") in files
        assert str(tmp_path / "constant" / "fluid" / "thermophysicalProperties") in files

    def test_multiregion_phase_files_included(self, tmp_path):
        self._make_multiregion_case(tmp_path)
        (tmp_path / "constant" / "fluid" / "thermophysicalProperties.liquid").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "constant" / "fluid" / "thermophysicalProperties.liquid") in files

    def test_multiregion_no_duplicates(self, tmp_path):
        self._make_multiregion_case(tmp_path)
        files = list_case_files(str(tmp_path))
        assert len(files) == len(set(files))

    def test_single_region_case_unaffected(self, tmp_path):
        (tmp_path / "system").mkdir()
        (tmp_path / "system" / "controlDict").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "system" / "controlDict") in files

    def test_field_files_in_region_subdir_included(self, tmp_path):
        """Files inside 0/<region>/ are included in the file list."""
        (tmp_path / "0").mkdir()
        (tmp_path / "0" / "fluid").mkdir()
        (tmp_path / "0" / "fluid" / "p").write_text("", encoding="utf-8")
        (tmp_path / "0" / "fluid" / "U").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "0" / "fluid" / "p") in files
        assert str(tmp_path / "0" / "fluid" / "U") in files

    def test_field_files_direct_and_region_both_included(self, tmp_path):
        """Direct 0/* files and 0/<region>/* files coexist in the list."""
        (tmp_path / "0").mkdir()
        (tmp_path / "0" / "p").write_text("", encoding="utf-8")
        (tmp_path / "0" / "fluid").mkdir()
        (tmp_path / "0" / "fluid" / "p").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "0" / "p") in files
        assert str(tmp_path / "0" / "fluid" / "p") in files

    def test_field_region_subdir_orig_included(self, tmp_path):
        """Files inside 0.orig/<region>/ are included."""
        (tmp_path / "0.orig").mkdir()
        (tmp_path / "0.orig" / "solid").mkdir()
        (tmp_path / "0.orig" / "solid" / "T").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "0.orig" / "solid" / "T") in files

    def test_field_region_no_deeper_recursion(self, tmp_path):
        """Files nested two levels deep (0/<region>/sub/file) are not included."""
        (tmp_path / "0").mkdir()
        (tmp_path / "0" / "fluid").mkdir()
        (tmp_path / "0" / "fluid" / "sub").mkdir()
        (tmp_path / "0" / "fluid" / "sub" / "p").write_text("", encoding="utf-8")
        files = list_case_files(str(tmp_path))
        assert str(tmp_path / "0" / "fluid" / "sub" / "p") not in files


# ── detect_time_dirs ──────────────────────────────────────────────────────────

class TestDetectTimeDirs:
    def test_returns_empty_for_empty_case(self, tmp_path):
        """No numeric directories → empty list."""
        assert detect_time_dirs(str(tmp_path)) == []

    def test_returns_empty_for_missing_case(self, tmp_path):
        """Non-existent directory does not raise and returns empty list."""
        assert detect_time_dirs(str(tmp_path / "does_not_exist")) == []

    def test_detects_integer_time_dirs(self, tmp_path):
        """Integer-named directories such as '1' and '2' are returned."""
        (tmp_path / "1").mkdir()
        (tmp_path / "2").mkdir()
        result = detect_time_dirs(str(tmp_path))
        assert "1" in result
        assert "2" in result

    def test_detects_float_time_dirs(self, tmp_path):
        """Float-named directories such as '0.5' and '1.5' are returned."""
        (tmp_path / "0.5").mkdir()
        (tmp_path / "1.5").mkdir()
        result = detect_time_dirs(str(tmp_path))
        assert "0.5" in result
        assert "1.5" in result

    def test_excludes_0_and_0_orig(self, tmp_path):
        """'0' and '0.orig' are excluded because they are FIELD_DIRS."""
        (tmp_path / "0").mkdir()
        (tmp_path / "0.orig").mkdir()
        (tmp_path / "1").mkdir()
        result = detect_time_dirs(str(tmp_path))
        assert "0" not in result
        assert "0.orig" not in result
        assert "1" in result

    def test_excludes_non_numeric_dirs(self, tmp_path):
        """Non-numeric directories like 'system' and 'constant' are excluded."""
        (tmp_path / "system").mkdir()
        (tmp_path / "constant").mkdir()
        (tmp_path / "processor0").mkdir()
        (tmp_path / "1").mkdir()
        result = detect_time_dirs(str(tmp_path))
        assert "system" not in result
        assert "constant" not in result
        assert "processor0" not in result
        assert "1" in result

    def test_sorted_numerically(self, tmp_path):
        """Results are sorted in ascending numeric order."""
        for name in ("10", "0.5", "1", "100"):
            (tmp_path / name).mkdir()
        result = detect_time_dirs(str(tmp_path))
        assert result == ["0.5", "1", "10", "100"]

    def test_files_not_treated_as_dirs(self, tmp_path):
        """A file named with a number is not included (only directories)."""
        (tmp_path / "1").write_text("", encoding="utf-8")
        assert "1" not in detect_time_dirs(str(tmp_path))

    def test_returns_only_names_not_paths(self, tmp_path):
        """Returns bare directory names, not absolute paths."""
        (tmp_path / "2").mkdir()
        result = detect_time_dirs(str(tmp_path))
        assert result == ["2"]
        assert "/" not in result[0]


class TestDetectPolyMesh:
    @staticmethod
    def _write_owner(tmp_path, note=True):
        poly_mesh = tmp_path / "constant" / "polyMesh"
        poly_mesh.mkdir(parents=True)
        owner = poly_mesh / "owner"
        body = (
            'FoamFile\n{\n    note        "nPoints:9261  nCells:8000  '
            'nFaces:25200  nInternalFaces:22800";\n}\n'
            if note
            else "FoamFile\n{\n}\n"
        )
        owner.write_text(body, encoding="utf-8")
        return owner

    def test_returns_none_when_no_polymesh(self, tmp_path):
        """No constant/polyMesh/ at all → None."""
        assert detect_poly_mesh(str(tmp_path)) is None

    def test_returns_none_when_owner_missing(self, tmp_path):
        """polyMesh/ exists but owner file is missing → None."""
        (tmp_path / "constant" / "polyMesh").mkdir(parents=True)
        assert detect_poly_mesh(str(tmp_path)) is None

    def test_parses_counts_from_note(self, tmp_path):
        """Counts are parsed from the owner file's FoamFile note field."""
        self._write_owner(tmp_path)
        info = detect_poly_mesh(str(tmp_path))
        assert info is not None
        assert info.n_points == 9261
        assert info.n_cells == 8000
        assert info.n_faces == 25200

    def test_a_compressed_owner_is_a_mesh_too(self, tmp_path):
        """writeCompression on leaves owner.gz only; the list said "no mesh"."""
        import gzip

        owner = self._write_owner(tmp_path)
        gz = owner.with_name("owner.gz")
        gz.write_bytes(gzip.compress(owner.read_bytes()))
        owner.unlink()
        info = detect_poly_mesh(str(tmp_path))
        assert info is not None
        assert (info.n_points, info.n_cells, info.n_faces) == (9261, 8000, 25200)

    def test_counts_none_when_note_unparseable(self, tmp_path):
        """Owner file present but without a parseable note → counts are None, still 'present'."""
        self._write_owner(tmp_path, note=False)
        info = detect_poly_mesh(str(tmp_path))
        assert info is not None
        assert info.n_cells is None
        assert info.n_points is None
        assert info.n_faces is None

    def test_stale_false_without_blockmeshdict(self, tmp_path):
        """No blockMeshDict to compare against → not considered stale."""
        self._write_owner(tmp_path)
        info = detect_poly_mesh(str(tmp_path))
        assert info.stale is False

    def test_stale_true_when_dict_newer_than_owner(self, tmp_path):
        """blockMeshDict modified after the mesh was generated → stale."""
        owner = self._write_owner(tmp_path)
        (tmp_path / "system").mkdir()
        dict_path = tmp_path / "system" / "blockMeshDict"
        dict_path.write_text("...", encoding="utf-8")
        now = time.time()
        os.utime(owner, (now - 100, now - 100))
        os.utime(dict_path, (now, now))
        info = detect_poly_mesh(str(tmp_path))
        assert info.stale is True

    def test_stale_false_when_owner_newer_than_dict(self, tmp_path):
        """Mesh generated after the last blockMeshDict edit → not stale."""
        owner = self._write_owner(tmp_path)
        (tmp_path / "system").mkdir()
        dict_path = tmp_path / "system" / "blockMeshDict"
        dict_path.write_text("...", encoding="utf-8")
        now = time.time()
        os.utime(dict_path, (now - 100, now - 100))
        os.utime(owner, (now, now))
        info = detect_poly_mesh(str(tmp_path))
        assert info.stale is False


class TestVariantDictFiles:
    """Extra copies of a viewer dictionary are listed without being added by hand.

    `topoSet -dict system/topoSetDict-slices` runs one of several, and the tutorials use
    `topoSetDict.1` / `.2` / `.3` for the same reason. A fixed name list cannot enumerate
    those, so each previously had to go through the Add files dialog.
    """

    @pytest.fixture
    def case(self, tmp_path):
        # Its own directory, not tmp_path itself: the copy test needs a destination that
        # is not inside the source.
        case_dir = tmp_path / "case"
        (case_dir / "system").mkdir(parents=True)
        (case_dir / "system" / "topoSetDict").write_text("actions ();", encoding="utf-8")
        return case_dir

    def _system_names(self, case):
        return sorted(
            Path(p).name for p in list_case_files(str(case)) if f"{os.sep}system{os.sep}" in p
        )

    @pytest.mark.parametrize("name", [
        "topoSetDict-slices", "topoSetDict.1", "topoSetDict2", "topoSetDict.patches",
    ])
    def test_a_variant_spelling_is_listed(self, case, name):
        # The separator varies and is sometimes absent, which is why this is a prefix
        # match rather than the `<stem>.*` the phase files use.
        (case / "system" / name).write_text("actions ();", encoding="utf-8")
        assert name in self._system_names(case)

    @pytest.mark.parametrize("base", [
        "blockMeshDict", "setFieldsDict", "snappyHexMeshDict", "topoSetDict",
    ])
    def test_every_viewer_dictionary_gets_the_same_treatment(self, case, base):
        (case / "system" / f"{base}-variant").write_text("// x\n", encoding="utf-8")
        assert f"{base}-variant" in self._system_names(case)

    def test_the_base_name_is_not_duplicated(self, case):
        # TARGET_FILES has already added it; the glob matches it again.
        assert self._system_names(case).count("topoSetDict") == 1

    def test_an_unrelated_name_is_not_swept_in(self, case):
        # The rule is scoped to the four dictionaries a case may legitimately hold several
        # of, not to every file whose name resembles a target.
        (case / "system" / "controlDict.backup").write_text("// x\n", encoding="utf-8")
        (case / "system" / "myNotes").write_text("// x\n", encoding="utf-8")
        names = self._system_names(case)
        assert "controlDict.backup" not in names
        assert "myNotes" not in names

    def test_a_directory_named_like_a_variant_is_not_listed(self, case):
        (case / "system" / "topoSetDict.d").mkdir()
        assert "topoSetDict.d" not in self._system_names(case)

    def test_a_case_with_no_variants_is_unchanged(self, case):
        assert self._system_names(case) == ["topoSetDict"]

    def test_variants_are_copied_with_the_case(self, case, tmp_path):
        # list_case_files is what case_copier copies, so a duplicate keeps them.
        from services.case_copier import copy_visible_files

        (case / "system" / "topoSetDict-slices").write_text("actions ();", encoding="utf-8")
        dest = tmp_path / "copy"
        copy_visible_files(str(case), dest)   # dest is a Path, not a str
        assert (dest / "system" / "topoSetDict-slices").is_file()


class TestSuffixedVariants:
    """Suffixed variants of every other listed dictionary, gated by their header.

    `decomposeParDict.4`, `controlDict.orig`, `refineMeshDict.tier6`: complete
    dictionaries a command names with `-dict` or a script copies into place.
    A separator must follow the listed name and the file's own `FoamFile`
    `object` must agree (foam/variants.py), which keeps out different
    dictionaries that share a prefix, copy-pasted headers and fragments.
    """

    @staticmethod
    def _dict(obj: str, body: str = "") -> str:
        return (
            "FoamFile\n{\n    version 2.0;\n    format ascii;\n    class dictionary;\n"
            f"    object {obj};\n}}\n{body}"
        )

    @pytest.fixture
    def case(self, tmp_path):
        case_dir = tmp_path / "case"
        (case_dir / "system").mkdir(parents=True)
        (case_dir / "constant").mkdir()
        (case_dir / "system" / "controlDict").write_text(self._dict("controlDict"))
        (case_dir / "system" / "decomposeParDict").write_text(self._dict("decomposeParDict"))
        return case_dir

    def _names(self, case):
        return sorted(os.path.relpath(p, case) for p in list_case_files(str(case)))

    @pytest.mark.parametrize("name, obj", [
        ("decomposeParDict.4", "decomposeParDict"),
        ("decomposeParDict-2x3x2", "decomposeParDict"),
        ("controlDict.orig", "controlDict"),
        ("controlDict.flow", "controlDict.flow"),
    ])
    def test_a_variant_with_an_agreeing_header_is_listed(self, case, name, obj):
        (case / "system" / name).write_text(self._dict(obj))
        assert os.path.join("system", name) in self._names(case)

    def test_constant_variants_too(self, case):
        (case / "constant" / "dynamicMeshDict.sixDoF").write_text(self._dict("dynamicMeshDict.sixDoF"))
        assert os.path.join("constant", "dynamicMeshDict.sixDoF") in self._names(case)

    @pytest.mark.parametrize("name, text", [
        ("controlDict.backup", "// no header\n"),                 # a fragment
        ("decomposeParDict.4", "FoamFile { object fvSchemes; }\n"),  # a copy-pasted header
        ("sampleDict", "FoamFile { object sampleDict; }\n"),     # no separator after "sample"
    ])
    def test_not_a_variant(self, case, name, text):
        (case / "system" / name).write_text(text)
        assert os.path.join("system", name) not in self._names(case)

    def test_listed_variant_base(self, case):
        from services.case_loader import listed_variant_base

        (case / "system" / "decomposeParDict.4").write_text(self._dict("decomposeParDict"))
        (case / "system" / "topoSetDict-slices").write_text("actions ();")
        assert listed_variant_base(str(case / "system" / "decomposeParDict.4")) == "decomposeParDict"
        # The viewer dictionaries' prefix rule needs no header.
        assert listed_variant_base(str(case / "system" / "topoSetDict-slices")) == "topoSetDict"
        assert listed_variant_base(str(case / "system" / "controlDict")) is None

    def test_per_phase_reacting_dictionaries(self, case):
        for name in ("chemistryProperties.gas", "combustionProperties.vapour"):
            (case / "constant" / name).write_text(self._dict(name))
        names = self._names(case)
        assert os.path.join("constant", "chemistryProperties.gas") in names
        assert os.path.join("constant", "combustionProperties.vapour") in names
