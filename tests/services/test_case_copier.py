# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Tests for services/case_copier.py (service level, no UI)."""
from __future__ import annotations

import json

import pytest

from services.case_copier import copy_visible_files
from services.case_files_config import CaseFilesConfig


@pytest.fixture
def case_dir(tmp_path):
    """A minimal case with visible files plus entries list_case_files hides."""
    case = tmp_path / "myCase"
    (case / "system").mkdir(parents=True)
    (case / "constant").mkdir()
    (case / "0").mkdir()
    (case / "system" / "controlDict").write_text("application interFoam;\n")
    (case / "system" / "blockMeshDict").write_text("vertices ();\n")
    (case / "constant" / "transportProperties").write_text("nu 1e-06;\n")
    (case / "0" / "U").write_text("dimensions [0 1 -1 0 0 0 0];\n")
    (case / "Allrun").write_text("#!/bin/sh\nblockMesh\n")
    # Entries the file list never shows: run logs, results, unlisted files.
    (case / "log.blockMesh").write_text("Build: 12\n")
    (case / "0.5").mkdir()
    (case / "0.5" / "U").write_text("results\n")
    (case / "notes.txt").write_text("scratch\n")
    return case


class TestCopyVisibleFiles:
    def test_copies_visible_files_preserving_layout(self, case_dir, tmp_path):
        dest = tmp_path / "copy"
        copy_visible_files(str(case_dir), dest)
        assert (dest / "system" / "controlDict").read_text() == "application interFoam;\n"
        assert (dest / "system" / "blockMeshDict").is_file()
        assert (dest / "constant" / "transportProperties").is_file()
        assert (dest / "0" / "U").is_file()
        assert (dest / "Allrun").is_file()

    def test_skips_hidden_entries(self, case_dir, tmp_path):
        dest = tmp_path / "copy"
        copy_visible_files(str(case_dir), dest)
        assert not (dest / "log.blockMesh").exists()
        assert not (dest / "0.5").exists()
        assert not (dest / "notes.txt").exists()

    def test_extra_files_and_config_carry_over(self, case_dir, tmp_path):
        config = CaseFilesConfig(str(case_dir))
        config.add_file("notes.txt")
        config.save()
        dest = tmp_path / "copy"
        copy_visible_files(str(case_dir), dest)
        assert (dest / "notes.txt").is_file()
        config_copy = dest / config.config_filename
        assert config_copy.is_file()
        assert "notes.txt" in json.loads(config_copy.read_text())["extra_files"]

    def test_works_without_config_file(self, case_dir, tmp_path):
        dest = tmp_path / "copy"
        copy_visible_files(str(case_dir), dest)
        assert not (dest / CaseFilesConfig(str(case_dir)).config_filename).exists()

    def test_creates_nested_destination(self, case_dir, tmp_path):
        dest = tmp_path / "a" / "b" / "copy"
        copy_visible_files(str(case_dir), dest)
        assert (dest / "system" / "controlDict").is_file()


class TestEntriesOutsideTheCase:
    """Duplicate Case copies source/rel to dest/rel, so a "../" entry would write
    outside the new case. Such entries are refused when the config is read."""

    def test_parent_entry_writes_nothing_outside_dest(self, case_dir, tmp_path):
        outside = tmp_path / "outside.txt"
        outside.write_text("attacker\n")
        (case_dir / ".foam-editor-files.json").write_text(
            json.dumps({"extra_files": ["../outside.txt", str(outside)]})
        )
        dest = tmp_path / "parent" / "copy"
        copy_visible_files(str(case_dir), dest)
        assert not (tmp_path / "parent" / "outside.txt").exists()
        assert (dest / "system" / "controlDict").is_file()


def test_extra_directories_and_in_case_includes_are_copied(case_dir, tmp_path):
    """Both are in the file list; the "visible files" copy left them out."""
    (case_dir / "geometry").mkdir()
    (case_dir / "geometry" / "notes.dat").write_text("x\n")
    (case_dir / "system" / "controlDict").write_text(
        'application interFoam;\n#include "sharedSettings"\n'
    )
    (case_dir / "system" / "sharedSettings").write_text("endTime 1;\n")
    outside = tmp_path / "elsewhere"
    outside.write_text("deltaT 1;\n")
    (case_dir / "system" / "blockMeshDict").write_text(f'#include "{outside}"\nvertices ();\n')
    config = CaseFilesConfig(str(case_dir))
    config.add_dir("geometry")
    config.save()

    dest = tmp_path / "copy"
    report = copy_visible_files(str(case_dir), dest)

    assert (dest / "geometry" / "notes.dat").read_text() == "x\n"
    assert (dest / "system" / "sharedSettings").read_text() == "endTime 1;\n"
    assert "system/sharedSettings" in report.copied
    assert not (dest / "elsewhere").exists() and not any("elsewhere" in c for c in report.copied)
