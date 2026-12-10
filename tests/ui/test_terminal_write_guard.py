# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""A command is not sent when the shell would write through a link in the case.

``_run_in_terminal`` already refused a command naming ``log.<x>`` that is a
link. Two writes escaped it because the command text does not name them: the
record file of a background run, and the log ``runApplication`` derives from
the program's name in an Allrun step.
"""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget

from services.background_run import PID_FILE, background_command


class _FakeTerminal(QWidget):
    def __init__(self):
        super().__init__()
        self.commands: list[str] = []

    def running_commands(self) -> list[str]:
        return []

    def ensure_directory(self, path) -> bool:
        return True

    def set_working_directory(self, path) -> bool:
        return True

    def run_command(self, cmd: str) -> None:
        self.commands.append(cmd)

    def cleanup(self) -> None:
        pass


@pytest.fixture
def win(main_window, tmp_path, monkeypatch):
    case = tmp_path / "case"
    (case / "system").mkdir(parents=True)
    (case / "constant").mkdir()
    (case / "system" / "controlDict").write_text("application icoFoam;\n")
    main_window._load_case_dir(str(case))
    terminal = _FakeTerminal()
    monkeypatch.setattr(main_window, "terminal_panel", terminal)
    errors: list[str] = []
    monkeypatch.setattr(main_window, "_error", lambda title, message: errors.append(message))
    main_window.case = case
    main_window.errors = errors
    return main_window


def test_background_run_is_refused_when_its_record_file_is_a_link(win, tmp_path):
    (win.case / PID_FILE).symlink_to(tmp_path / "outside-file")
    win._run_in_terminal(background_command(["icoFoam"], "log.icoFoam", "icoFoam"))
    assert win.terminal_panel.commands == []
    assert len(win.errors) == 1 and PID_FILE in win.errors[0]
    assert not (tmp_path / "outside-file").exists()


def test_background_run_goes_ahead_over_an_ordinary_record_file(win):
    (win.case / PID_FILE).write_text("")
    win._run_in_terminal(background_command(["icoFoam"], "log.icoFoam", "icoFoam"))
    assert len(win.terminal_panel.commands) == 1 and win.errors == []


def test_allrun_step_is_refused_when_its_log_is_a_link(win, tmp_path):
    (win.case / "log.blockMesh").symlink_to(tmp_path / "outside-file")
    win._run_in_terminal(
        ". RunFunctions && runApplication blockMesh", menu="allrun_step", writes=["log.blockMesh"]
    )
    assert win.terminal_panel.commands == []
    assert len(win.errors) == 1 and "log.blockMesh" in win.errors[0]


def test_allrun_step_with_an_ordinary_log_runs(win):
    (win.case / "log.blockMesh").write_text("old\n")
    win._run_in_terminal(
        ". RunFunctions && runApplication -o blockMesh", menu="allrun_step", writes=["log.blockMesh"]
    )
    assert len(win.terminal_panel.commands) == 1 and win.errors == []
