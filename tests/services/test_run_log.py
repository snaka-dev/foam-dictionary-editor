# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""services/run_log.py: what a log on disk says about its run."""
from __future__ import annotations

from services import run_log
from services.run_log import DONE, FAILED, INCOMPLETE, NOT_RUN, log_names, log_state, read_tail

_HEAD = "Exec   : simpleFoam\nDate   : Nov 06 2026\nTime   : 10:59:14\nnProcs : 1\n\n"


def _log(tmp_path, body, name="log.simpleFoam"):
    (tmp_path / name).write_text(_HEAD + body, encoding="utf-8")
    return str(tmp_path)


def test_a_log_that_ends_in_end_is_done(tmp_path):
    assert log_state(_log(tmp_path, "Time = 1\n\nEnd\n\n"), "log.simpleFoam") == DONE


def test_a_parallel_end_line_counts(tmp_path):
    assert log_state(_log(tmp_path, "Time = 1\n[0] End\n"), "log.simpleFoam") == DONE


def test_either_fatal_error_or_a_crash_trace_is_a_failure(tmp_path):
    for body in (
        "--> FOAM FATAL ERROR: \nbad\n",
        "--> FOAM FATAL IO ERROR: (openfoam-2606)\nbad\n",
        "#0  Foam::sigFpe::sigHandler(int) at ??:?\n",
        "#0  Foam::sigSegv::sigHandler(int) at ??:?\n",
        "--> FOAM FATAL ERROR: \nbad\nEnd\n",       # an error wins over a later End
    ):
        assert log_state(_log(tmp_path, body), "log.simpleFoam") == FAILED


def test_neither_is_incomplete_and_no_log_is_not_run(tmp_path):
    case = _log(tmp_path, "Time = 1\n")
    assert log_state(case, "log.simpleFoam") == INCOMPLETE
    assert log_state(case, "log.missing") == NOT_RUN
    assert log_state(case, "") == NOT_RUN


def test_only_the_tail_is_read(tmp_path, monkeypatch):
    """An error far back in a long log is an earlier run's, or was recovered from."""
    monkeypatch.setattr(run_log, "STATE_TAIL_BYTES", 64)
    case = _log(tmp_path, "--> FOAM FATAL ERROR: \n" + "x" * 200 + "\nEnd\n")
    assert log_state(case, "log.simpleFoam") == DONE
    assert read_tail(str(tmp_path / "log.simpleFoam"), 4) == "End\n"


def test_log_names_lists_files_only_sorted(tmp_path):
    _log(tmp_path, "", "log.b")
    _log(tmp_path, "", "log.a")
    (tmp_path / "log.dir").mkdir()
    (tmp_path / "other").write_text("")
    assert log_names(str(tmp_path)) == ["log.a", "log.b"]
    assert log_names(str(tmp_path / "missing")) == []


def test_the_header_is_read(tmp_path):
    header = run_log.read_log_header(_log(tmp_path, ""), "log.simpleFoam")
    assert header.app == "simpleFoam" and header.nprocs == 1
    assert (header.started.month, header.started.hour) == (11, 10)
