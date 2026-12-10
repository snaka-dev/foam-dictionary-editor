# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""foamMonitor is not given text it would hand to gnuplot as commands."""
from __future__ import annotations

import pytest

from services.foam_monitor import unsafe_monitor_input


def _dat(tmp_path, text: str, name: str = "residuals.dat"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_ordinary_file_is_accepted(tmp_path):
    path = _dat(tmp_path, "# Residuals\n# Time\tUx\tUy\tp\n1 0.1 0.2 0.3\n")
    assert unsafe_monitor_input(path) is None


def test_file_without_header_is_accepted(tmp_path):
    assert unsafe_monitor_input(_dat(tmp_path, "1 0.1\n2 0.2\n")) is None


@pytest.mark.parametrize(
    "heading",
    [
        '# Time Ux";system("id");#',
        "# Time `id`",
        "# Time U\\x",
        "# Time U\x1bx",
    ],
)
def test_header_that_would_reach_gnuplot_is_refused(tmp_path, heading):
    path = _dat(tmp_path, f"# Residuals\n{heading}\n1 0.1\n")
    assert unsafe_monitor_input(path) == "header"


def test_only_the_last_header_line_counts(tmp_path):
    # foamMonitor takes its keys from `grep '^#' | tail -1`.
    path = _dat(tmp_path, '# "quoted" title\n# Time Ux\n1 0.1\n')
    assert unsafe_monitor_input(path) is None


def test_crlf_header_is_accepted(tmp_path):
    p = tmp_path / "r.dat"
    p.write_bytes(b"# Time Ux\r\n1 0.1\r\n")
    assert unsafe_monitor_input(str(p)) is None


@pytest.mark.parametrize("name", ['a"b.dat', "a`b.dat", "a\\b.dat", "a\nb.dat"])
def test_path_that_would_reach_gnuplot_is_refused(tmp_path, name):
    assert unsafe_monitor_input(_dat(tmp_path, "# Time Ux\n1 0.1\n", name)) == "path"


def test_missing_file_is_left_to_foam_monitor(tmp_path):
    assert unsafe_monitor_input(str(tmp_path / "nope.dat")) is None
