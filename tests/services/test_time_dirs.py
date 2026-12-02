# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""services/time_dirs.py: which names are time directories."""
from __future__ import annotations

import pytest

from services.case_loader import detect_time_dirs
from services.time_dirs import is_time_name, list_time_dirs, time_value


@pytest.mark.parametrize("name", ["0", "0.5", "100", "1e-05", "1.5E+3", "-1", ".5", "3."])
def test_names_openfoam_writes_are_times(name):
    assert time_value(name) == float(name)


@pytest.mark.parametrize(
    "name", ["nan", "inf", "-inf", "infinity", "1_0", " 1", "1 ", "0.orig", "constant", "", "1e"]
)
def test_what_only_python_takes_for_a_number_is_not(name):
    """A bare float() accepted the first seven of these."""
    assert time_value(name) is None and not is_time_name(name)


def test_the_listing_is_ascending_by_time_and_holds_directories_only(tmp_path):
    for name in ("10", "2", "0", "0.5", "nan", "0.orig", "system"):
        (tmp_path / name).mkdir()
    (tmp_path / "7").write_text("a file")
    assert list_time_dirs(str(tmp_path)) == ["0", "0.5", "2", "10"]
    assert list_time_dirs(str(tmp_path), include_zero=False) == ["0.5", "2", "10"]
    assert list_time_dirs(str(tmp_path / "missing")) == []


def test_detect_time_dirs_never_returns_zero(tmp_path):
    """Three callers filtered a "0" out of it that it never held."""
    for name in ("0", "1", "2"):
        (tmp_path / name).mkdir()
    assert detect_time_dirs(str(tmp_path)) == ["1", "2"]
    assert detect_time_dirs(str(tmp_path), ["2"]) == ["1"]
